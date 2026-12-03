"""
Captura de video para la estacion de inspeccion.

Lee la camara (stream de IP Webcam por Wi-Fi o indice de camara local) en un
hilo independiente y conserva solo el frame mas reciente. Asi el procesamiento
siempre trabaja sobre la imagen actual y no se acumula retraso aunque la
inferencia sea mas lenta que la camara.
"""

import logging
import threading
import time

import cv2

log = logging.getLogger(__name__)


class Camara:
    def __init__(self, fuente, reintento_seg: float = 2.0, timeout_ms: int = 5000):
        """
        fuente: URL del stream (ej. "http://192.168.0.9:8080/video")
                o indice de camara local (ej. 0).
        reintento_seg: espera entre intentos de reconexion.
        timeout_ms: tiempo maximo para abrir y leer el stream.
        """
        self.fuente = fuente
        self.reintento_seg = reintento_seg
        self.timeout_ms = timeout_ms

        self._cap = None
        self._frame = None
        self._lock = threading.Lock()
        self._hilo = None
        self._activa = threading.Event()

        # Estado publico (lo consulta la web a traves de /estado)
        self.conectada = False
        self.fps = 0.0
        self.error = None
        self.cuadros_leidos = 0

    # ------------------------------------------------------------------ #
    # API publica
    # ------------------------------------------------------------------ #
    def iniciar(self):
        """Arranca el hilo de lectura. No bloquea."""
        if self._activa.is_set():
            return
        self._activa.set()
        self._hilo = threading.Thread(target=self._bucle, name="camara", daemon=True)
        self._hilo.start()
        log.info("Camara iniciada: %s", self.fuente)

    def leer(self):
        """Devuelve (ok, copia_del_frame). ok=False si aun no hay imagen."""
        with self._lock:
            if self._frame is None:
                return False, None
            return True, self._frame.copy()

    def detener(self):
        """Detiene el hilo y libera la camara."""
        self._activa.clear()
        if self._hilo is not None:
            self._hilo.join(timeout=3.0)
            self._hilo = None
        self._liberar()
        with self._lock:
            self._frame = None
        self.conectada = False
        self.fps = 0.0
        log.info("Camara detenida")

    # Permite usar: with Camara(...) as cam:
    def __enter__(self):
        self.iniciar()
        return self

    def __exit__(self, *args):
        self.detener()

    # ------------------------------------------------------------------ #
    # Interno
    # ------------------------------------------------------------------ #
    def _abrir(self) -> bool:
        es_url = isinstance(self.fuente, str) and "://" in self.fuente
        if es_url:
            self._cap = cv2.VideoCapture(
                self.fuente,
                cv2.CAP_FFMPEG,
                [
                    cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.timeout_ms,
                    cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.timeout_ms,
                ],
            )
        else:
            self._cap = cv2.VideoCapture(int(self.fuente))

        if not self._cap.isOpened():
            self._liberar()
            return False

        # Buffer de 1 frame: evita que se acumulen imagenes viejas
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return True

    def _liberar(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _bucle(self):
        contador = 0
        inicio_fps = time.time()

        while self._activa.is_set():
            # 1. Conectar (o reconectar) si hace falta
            if self._cap is None:
                if self._abrir():
                    self.conectada = True
                    self.error = None
                    log.info("Camara conectada")
                else:
                    self.conectada = False
                    self.error = f"No se pudo abrir la camara: {self.fuente}"
                    log.warning("%s. Reintento en %.1f s", self.error, self.reintento_seg)
                    time.sleep(self.reintento_seg)
                    continue

            # 2. Leer un frame
            ok, frame = self._cap.read()
            if not ok or frame is None:
                self.conectada = False
                self.error = "Se perdio la senal de la camara"
                log.warning("%s. Reconectando...", self.error)
                self._liberar()
                time.sleep(self.reintento_seg)
                continue

            # 3. Guardar solo el mas reciente
            with self._lock:
                self._frame = frame
            self.cuadros_leidos += 1

            # 4. Medir FPS cada segundo
            contador += 1
            transcurrido = time.time() - inicio_fps
            if transcurrido >= 1.0:
                self.fps = contador / transcurrido
                contador = 0
                inicio_fps = time.time()

        self._liberar()