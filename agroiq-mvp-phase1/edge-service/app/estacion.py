"""
Estacion de inspeccion secuencial.

Flujo por frame:
  camara -> zona de inspeccion
         -> detector de presencia (comparacion con el fondo vacio)
              - si no hay objeto: no se ejecuta el modelo
              - si hay objeto:    YOLO clasifica (con filtro de confianza y tamano)
         -> estabilizador -> confirmacion (una por palta)
Por cada palta confirmada:
  - actualiza contadores y emite un "evento" (la web ilumina la categoria),
  - envia la imagen de la zona al backend como inspeccion del lote.
"""

import logging
import queue
import threading
import time
from typing import Optional

import cv2
import numpy as np
import requests
from ultralytics import YOLO

from app.camara import Camara
from app.categorias import CATEGORIAS, catalogo_panel, obtener, verificar_modelo
from app.estabilizador import CONFIRMADA, OBSERVANDO, Estabilizador

log = logging.getLogger(__name__)

COLOR_ESPERANDO = (200, 200, 200)    # gris
COLOR_OBSERVANDO = (0, 215, 255)     # amarillo
COLOR_CALIBRANDO = (255, 170, 0)     # azul
COLOR_NO_RECONOCIDO = (0, 140, 255)  # naranja


def recortar_zona(frame, ancho_frac: float, alto_frac: float):
    """Recorta un rectangulo centrado. Devuelve (recorte, (x1, y1, x2, y2))."""
    alto, ancho = frame.shape[:2]
    w, h = int(ancho * ancho_frac), int(alto * alto_frac)
    x1, y1 = (ancho - w) // 2, (alto - h) // 2
    x2, y2 = x1 + w, y1 + h
    return frame[y1:y2, x1:x2], (x1, y1, x2, y2)


def texto(img, msg, x, y, color=(255, 255, 255), escala=0.7, grosor=2):
    """Texto con borde negro para que se lea sobre cualquier fondo."""
    cv2.putText(img, msg, (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3, cv2.LINE_AA)
    cv2.putText(img, msg, (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor, cv2.LINE_AA)


# ====================================================================== #
# Detector de presencia (sustraccion de fondo)
# ====================================================================== #
class DetectorPresencia:
    """
    Decide si hay un objeto en la zona comparandola con una referencia del
    fondo vacio. La referencia se toma al iniciar (promedio de varios frames)
    y se adapta lentamente a cambios de luz mientras la zona esta vacia.
    """

    def __init__(self, frames_calibracion: int = 15, umbral_pixel: int = 25,
                 presencia_min: float = 0.12, alfa_fondo: float = 0.02, ancho: int = 160):
        self.frames_calibracion = frames_calibracion
        self.umbral_pixel = umbral_pixel        # diferencia minima de gris (0-255) para contar un pixel
        self.presencia_min = presencia_min      # fraccion minima de pixeles distintos para "hay objeto"
        self.alfa_fondo = alfa_fondo            # velocidad de adaptacion a cambios de luz
        self.ancho = ancho                      # se trabaja en pequeno: rapido y menos ruido
        self._kernel = np.ones((3, 3), np.uint8)
        self.reiniciar()

    def reiniciar(self):
        """Descarta la referencia: los proximos frames vuelven a calibrar."""
        self._fondo = None
        self._n = 0
        self.calibrando = True
        self.fraccion = 0.0
        self.presente = False

    @property
    def progreso_calibracion(self) -> float:
        return min(self._n / self.frames_calibracion, 1.0)

    def _preparar(self, zona):
        h, w = zona.shape[:2]
        alto = max(1, int(h * self.ancho / w))
        pequena = cv2.resize(zona, (self.ancho, alto), interpolation=cv2.INTER_AREA)
        gris = cv2.cvtColor(pequena, cv2.COLOR_BGR2GRAY)
        return cv2.GaussianBlur(gris, (5, 5), 0)

    def actualizar(self, zona) -> bool:
        """Procesa un frame de la zona. Devuelve True si hay un objeto."""
        gris = self._preparar(zona)

        # Si cambio la resolucion de la camara, la referencia ya no sirve
        if self._fondo is not None and self._fondo.shape != gris.shape:
            self.reiniciar()

        # ---- Calibracion: promedio de los primeros frames (zona vacia) ----
        if self.calibrando:
            if self._n == 0:
                self._fondo = gris.astype(np.float32)
            else:
                cv2.accumulateWeighted(gris, self._fondo, 1.0 / (self._n + 1))
            self._n += 1
            if self._n >= self.frames_calibracion:
                self.calibrando = False
                log.info("Fondo calibrado")
            self.presente = False
            self.fraccion = 0.0
            return False

        # ---- Comparacion con la referencia ----
        diferencia = cv2.absdiff(gris, cv2.convertScaleAbs(self._fondo))
        _, mascara = cv2.threshold(diferencia, self.umbral_pixel, 255, cv2.THRESH_BINARY)
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, self._kernel)   # quita puntos sueltos (ruido)
        self.fraccion = cv2.countNonZero(mascara) / mascara.size
        self.presente = self.fraccion >= self.presencia_min

        # Adaptacion lenta a la luz, solo con la zona vacia
        if not self.presente:
            cv2.accumulateWeighted(gris, self._fondo, self.alfa_fondo)
        return self.presente


# ====================================================================== #
# Estacion
# ====================================================================== #
class Estacion:
    def __init__(
        self,
        ruta_modelo: str,
        dispositivo: str = "cpu",
        tamano: int = 640,
        confianza_min: float = 0.7,
        area_min: float = 0.15,
        frames_confirmacion: int = 5,
        frames_ausencia: int = 8,
        zona_ancho: float = 0.5,
        zona_alto: float = 0.8,
        frames_calibracion: int = 15,
        umbral_pixel: int = 25,
        presencia_min: float = 0.12,
        backend_url: str = "http://backend:8080",
        calidad_video: int = 70,
        ancho_video: int = 960,
    ):
        self.dispositivo = dispositivo
        self.tamano = tamano
        self.confianza_min = confianza_min
        self.area_min = area_min
        self.zona_ancho = zona_ancho
        self.zona_alto = zona_alto
        self.backend_url = backend_url.rstrip("/")
        self.calidad_video = calidad_video
        self.ancho_video = ancho_video

        # ---- Modelo (se carga una sola vez) ----
        log.info("Cargando modelo %s en %s", ruta_modelo, dispositivo)
        self.modelo = YOLO(ruta_modelo, task="detect")
        self.modelo.to(dispositivo)
        faltantes = verificar_modelo(self.modelo.names)
        if faltantes:
            log.warning("Clases del modelo sin categoria: %s", faltantes)

        # ---- Sesion ----
        self._lock = threading.Lock()
        self._hilo: Optional[threading.Thread] = None
        self._activa = threading.Event()
        self._pedido_recalibrar = threading.Event()
        self.camara: Optional[Camara] = None
        self.estabilizador = Estabilizador(frames_confirmacion, frames_ausencia)
        self.presencia = DetectorPresencia(frames_calibracion, umbral_pixel, presencia_min)
        self._no_reconocido = False
        self._jpeg: Optional[bytes] = None
        self._token: Optional[str] = None
        self._reiniciar_estado(lote=None, fuente=None)

        # ---- Envio al backend (hilo permanente con cola) ----
        self._cola: "queue.Queue" = queue.Queue(maxsize=100)
        threading.Thread(target=self._bucle_envio, name="envio", daemon=True).start()

    # ================================================================== #
    # API publica (la usa main.py)
    # ================================================================== #
    def iniciar(self, lote: str, token: str, fuente_camara: str):
        """Inicia una sesion de inspeccion para un lote."""
        with self._lock:
            if self._activa.is_set():
                raise RuntimeError("Ya hay una inspeccion en curso. Detenla antes de iniciar otra.")
            self._token = token
            self._reiniciar_estado(lote=lote, fuente=fuente_camara)
            self.estabilizador.reiniciar()
            self.presencia.reiniciar()
            self._pedido_recalibrar.clear()
            self.camara = Camara(fuente_camara)
            self.camara.iniciar()
            self._activa.set()
        self._hilo = threading.Thread(target=self._bucle, name="inspeccion", daemon=True)
        self._hilo.start()
        log.info("Inspeccion iniciada | lote=%s | camara=%s", lote, fuente_camara)

    def detener(self):
        """Detiene la sesion actual (los envios pendientes se completan)."""
        self._activa.clear()
        if self._hilo is not None:
            self._hilo.join(timeout=5.0)
            self._hilo = None
        if self.camara is not None:
            self.camara.detener()
            self.camara = None
        with self._lock:
            self._estado["activa"] = False
            self._jpeg = None
        log.info("Inspeccion detenida")

    def recalibrar(self):
        """Pide tomar de nuevo la referencia del fondo (la zona debe estar vacia)."""
        self._pedido_recalibrar.set()
        log.info("Recalibracion de fondo solicitada")

    def estado(self) -> dict:
        """Copia del estado actual para la web."""
        with self._lock:
            e = dict(self._estado)
            e["conteo"] = dict(self._estado["conteo"])
            e["envio"] = dict(self._estado["envio"])
            e["envio"]["pendientes"] = self._cola.qsize()
        cam = self.camara
        e["camara"] = {
            "fuente": e.pop("fuente"),
            "conectada": bool(cam and cam.conectada),
            "fps": round(cam.fps, 1) if cam else 0.0,
            "error": cam.error if cam else None,
        }
        e["estabilizador"] = {
            "estado": self.estabilizador.estado,
            "progreso": round(self.estabilizador.progreso, 2),
        }
        e["presencia"] = {
            "calibrando": self.presencia.calibrando,
            "progresoCalibracion": round(self.presencia.progreso_calibracion, 2),
            "presente": self.presencia.presente,
            "fraccion": round(self.presencia.fraccion, 3),
        }
        e["categorias"] = catalogo_panel()
        return e

    def jpeg_actual(self) -> Optional[bytes]:
        """Ultimo frame anotado en JPEG (para el video en vivo)."""
        with self._lock:
            return self._jpeg

    # ================================================================== #
    # Bucle de inspeccion
    # ================================================================== #
    def _bucle(self):
        ultimo_cuadro = -1
        while self._activa.is_set():
            cam = self.camara
            if cam is None:
                break

            # Procesar solo frames nuevos
            if cam.cuadros_leidos == ultimo_cuadro:
                time.sleep(0.005)
                continue
            ok, frame = cam.leer()
            if not ok:
                time.sleep(0.05)
                continue
            ultimo_cuadro = cam.cuadros_leidos

            try:
                self._procesar(frame)
            except Exception:
                log.exception("Error procesando un frame (se continua)")

    def _procesar(self, frame):
        if self._pedido_recalibrar.is_set():
            self._pedido_recalibrar.clear()
            self.presencia.reiniciar()
            self.estabilizador.reiniciar()

        zona, caja_zona = recortar_zona(frame, self.zona_ancho, self.zona_alto)

        # 1. ¿Hay un objeto? Si no, el modelo ni se ejecuta
        presente = self.presencia.actualizar(zona)
        if presente:
            clase, confianza = self._clasificar(zona)
        else:
            clase, confianza = None, 0.0
        self._no_reconocido = presente and clase is None

        # 2. Estabilizador: una decision por palta
        confirmacion = self.estabilizador.actualizar(clase, confianza)
        if confirmacion is not None:
            self._registrar(confirmacion, zona)

        self._dibujar(frame, caja_zona)

    def _clasificar(self, zona):
        """
        Devuelve (clase, confianza) o (None, 0.0).
        Filtros: confianza >= confianza_min y recuadro >= area_min de la zona.
        Regla: si hay algun defecto valido, gana el de mayor confianza;
        si no, 'Good' si cumple los filtros.
        """
        r = self.modelo.predict(
            source=zona, device=self.dispositivo, imgsz=self.tamano,
            conf=self.confianza_min, verbose=False,
        )[0]

        area_zona = float(zona.shape[0] * zona.shape[1])
        mejor_defecto, mejor_optima = (None, 0.0), (None, 0.0)
        for caja in r.boxes:
            nombre = r.names[int(caja.cls.item())]
            conf = float(caja.conf.item())
            if nombre not in CATEGORIAS:
                continue
            x1, y1, x2, y2 = caja.xyxy[0].tolist()
            if (x2 - x1) * (y2 - y1) / area_zona < self.area_min:
                continue   # recuadro demasiado pequeno: no es una palta en la zona
            if CATEGORIAS[nombre].es_merma:
                if conf > mejor_defecto[1]:
                    mejor_defecto = (nombre, conf)
            elif conf > mejor_optima[1]:
                mejor_optima = (nombre, conf)

        if mejor_defecto[0] is not None:
            return mejor_defecto
        if mejor_optima[0] is not None:
            return mejor_optima
        return None, 0.0

    def _registrar(self, confirmacion, zona):
        """Actualiza contadores, emite el evento y encola el envio."""
        cat = obtener(confirmacion.categoria)
        with self._lock:
            e = self._estado
            e["conteo"][cat.clave] = e["conteo"].get(cat.clave, 0) + 1
            e["total"] += 1
            if cat.es_merma:
                e["merma"] += 1
            else:
                e["optima"] += 1
            e["evento"] = {
                "id": e["evento"]["id"] + 1,
                "clave": cat.clave,
                "nombre": cat.nombre,
                "esMerma": cat.es_merma,
                "destino": cat.destino,
                **confirmacion.a_dict(),
            }
            lote, token = e["lote"], self._token

        log.info("Palta confirmada: %s (%.0f%%)", cat.nombre, confirmacion.confianza * 100)

        ok, buf = cv2.imencode(".jpg", zona, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not ok:
            log.error("No se pudo codificar la imagen de la palta")
            return
        nombre_archivo = f"secuencial-{int(time.time() * 1000)}-{cat.clave}.jpg"
        try:
            self._cola.put_nowait((lote, token, nombre_archivo, buf.tobytes()))
        except queue.Full:
            with self._lock:
                self._estado["envio"]["errores"] += 1
                self._estado["envio"]["ultimoError"] = "Cola de envio llena; se descarto una imagen"

    def _dibujar(self, frame, caja_zona):
        """Dibuja el recuadro de inspeccion y genera el JPEG del video."""
        x1, y1, x2, y2 = caja_zona
        est = self.estabilizador.estado
        barra = None   # fraccion de la barra bajo el recuadro (None = sin barra)

        if self.presencia.calibrando:
            color = COLOR_CALIBRANDO
            etiqueta = "Calibrando fondo: deje el recuadro vacio"
            barra = self.presencia.progreso_calibracion
        elif est == CONFIRMADA and self.estabilizador.ultima is not None:
            cat = obtener(self.estabilizador.ultima.categoria)
            color = cat.color_bgr
            etiqueta = f"{cat.etiqueta_video} {self.estabilizador.ultima.confianza * 100:.0f}%"
        elif est == OBSERVANDO:
            color = COLOR_OBSERVANDO
            etiqueta = f"Analizando... {int(self.estabilizador.progreso * 100)}%"
            barra = self.estabilizador.progreso
        elif self._no_reconocido:
            color = COLOR_NO_RECONOCIDO
            etiqueta = "Objeto no reconocido como palta"
        else:
            color = COLOR_ESPERANDO
            etiqueta = "Coloque la palta en el recuadro"

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 4)
        texto(frame, etiqueta, x1, max(y1 - 12, 25), color)
        if barra is not None:
            ancho = int((x2 - x1) * barra)
            cv2.rectangle(frame, (x1, y2 + 6), (x1 + ancho, y2 + 16), color, -1)

        if self.camara is not None:
            texto(frame, f"FPS: {self.camara.fps:.0f}", 10, 30, escala=0.6)

        # Reducir tamano para no saturar la red del navegador
        alto, ancho = frame.shape[:2]
        if ancho > self.ancho_video:
            nuevo_alto = int(alto * self.ancho_video / ancho)
            frame = cv2.resize(frame, (self.ancho_video, nuevo_alto))

        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.calidad_video])
        if ok:
            with self._lock:
                self._jpeg = buf.tobytes()

    # ================================================================== #
    # Envio al backend
    # ================================================================== #
    def _bucle_envio(self):
        sesion = requests.Session()
        while True:
            lote, token, nombre_archivo, datos = self._cola.get()
            try:
                resp = sesion.post(
                    f"{self.backend_url}/api/batches/{lote}/inspections",
                    headers={"Authorization": f"Bearer {token}"},
                    files={"file": (nombre_archivo, datos, "image/jpeg")},
                    timeout=(5, 90),
                )
                if resp.status_code == 201:
                    with self._lock:
                        self._estado["envio"]["enviadas"] += 1
                    log.info("Inspeccion guardada en %s (%s)", lote, nombre_archivo)
                else:
                    self._error_envio(self._mensaje_http(resp))
            except requests.RequestException as ex:
                self._error_envio(f"Backend no disponible: {ex.__class__.__name__}")
            finally:
                self._cola.task_done()

    @staticmethod
    def _mensaje_http(resp) -> str:
        try:
            detalle = resp.json().get("message", "")
        except ValueError:
            detalle = ""
        if resp.status_code == 401:
            return "Sesion expirada o invalida: vuelve a iniciar sesion en la web"
        if resp.status_code == 403:
            return "El usuario no tiene permiso para inspeccionar este lote"
        if resp.status_code == 404:
            return "Lote no encontrado para este usuario"
        return f"HTTP {resp.status_code}: {detalle or 'error del backend'}"

    def _error_envio(self, mensaje: str):
        log.warning("Error enviando inspeccion: %s", mensaje)
        with self._lock:
            self._estado["envio"]["errores"] += 1
            self._estado["envio"]["ultimoError"] = mensaje

    # ================================================================== #
    # Estado
    # ================================================================== #
    def _reiniciar_estado(self, lote, fuente):
        self._estado = {
            "activa": lote is not None,
            "lote": lote,
            "fuente": fuente,
            "conteo": {c.clave: 0 for c in CATEGORIAS.values()},
            "total": 0,
            "merma": 0,
            "optima": 0,
            "evento": {"id": 0},
            "envio": {"enviadas": 0, "errores": 0, "ultimoError": None},
        }