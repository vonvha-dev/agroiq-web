"""
edge-service: servicio de la estacion de inspeccion secuencial de AgroIQ.

Endpoints (la web los llama a traves de Nginx en /edge/...):
  GET  /health    Estado del servicio y del modelo
  GET  /estado    Contadores, ultimo evento, camara y envios (la web lo consulta seguido)
  POST /iniciar   Inicia la inspeccion de un lote   (requiere token de la web)
  POST /detener   Detiene la inspeccion             (requiere token de la web)
  GET  /video     Video en vivo anotado (MJPEG), para un <img> en la web
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import requests
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.estacion import Estacion

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("edge-service")


# ---------------------------------------------------------------------- #
# Configuracion (variables de entorno, definidas en compose.edge.yaml)
# ---------------------------------------------------------------------- #
def env_float(nombre, defecto):
    return float(os.getenv(nombre, defecto))


def env_int(nombre, defecto):
    return int(os.getenv(nombre, defecto))


MODELO = os.getenv("AI_MODEL_PATH", "/app/models/avocado.pt")
DISPOSITIVO = os.getenv("EDGE_DEVICE", "cpu")
BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8080").rstrip("/")
CAMARA_DEFECTO = os.getenv("EDGE_CAMARA_DEFECTO", "")
ROLES_PERMITIDOS = {"OPERARIO", "SUPERVISOR"}
ESQUEMAS_CAMARA = ("http://", "https://", "rtsp://")


# ---------------------------------------------------------------------- #
# Ciclo de vida: cargar el modelo una sola vez al arrancar
# ---------------------------------------------------------------------- #
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.estacion = None
    app.state.error = None
    if DISPOSITIVO not in {"cpu", "cuda"}:
        app.state.error = "EDGE_DEVICE debe ser cpu o cuda"
    elif not Path(MODELO).is_file():
        app.state.error = f"No se encontro el modelo en {MODELO}"
    else:
        try:
            app.state.estacion = Estacion(
                ruta_modelo=MODELO,
                dispositivo=DISPOSITIVO,
                tamano=env_int("EDGE_TAMANO", 640),
                confianza_min=env_float("EDGE_CONFIANZA_MIN", 0.7),
                area_min=env_float("EDGE_AREA_MIN", 0.15),
                frames_confirmacion=env_int("EDGE_FRAMES_CONFIRMACION", 5),
                frames_ausencia=env_int("EDGE_FRAMES_AUSENCIA", 8),
                zona_ancho=env_float("EDGE_ZONA_ANCHO", 0.5),
                zona_alto=env_float("EDGE_ZONA_ALTO", 0.8),
                frames_calibracion=env_int("EDGE_FRAMES_CALIBRACION", 15),
                umbral_pixel=env_int("EDGE_UMBRAL_PIXEL", 25),
                presencia_min=env_float("EDGE_PRESENCIA_MIN", 0.12),
                backend_url=BACKEND_URL,
            )
            log.info("Estacion lista (dispositivo=%s)", DISPOSITIVO)
        except Exception:
            log.exception("No se pudo iniciar la estacion")
            app.state.error = "Error al cargar el modelo; revisa docker logs"
    if app.state.error:
        log.error(app.state.error)
    yield
    if app.state.estacion is not None:
        app.state.estacion.detener()


app = FastAPI(title="AgroIQ Edge", version="1.0.0", lifespan=lifespan)


def estacion(request: Request) -> Estacion:
    est = request.app.state.estacion
    if est is None:
        raise HTTPException(503, request.app.state.error or "Estacion no disponible")
    return est


# ---------------------------------------------------------------------- #
# Validacion del usuario contra el backend
# ---------------------------------------------------------------------- #
def extraer_token(authorization: Optional[str]) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Inicia sesion en la web para usar la estacion")
    return authorization[7:]


def validar_usuario(token: str, lote: Optional[str] = None) -> dict:
    """Comprueba el token (y el lote, si se indica) consultando al backend."""
    cabeceras = {"Authorization": f"Bearer {token}"}
    try:
        r = requests.get(f"{BACKEND_URL}/api/auth/me", headers=cabeceras, timeout=5)
        if r.status_code == 401:
            raise HTTPException(401, "Sesion expirada; vuelve a iniciar sesion en la web")
        r.raise_for_status()
        usuario = r.json()
        if usuario.get("role") not in ROLES_PERMITIDOS:
            raise HTTPException(403, "Solo operarios y supervisores pueden usar la estacion")

        if lote is not None:
            r = requests.get(f"{BACKEND_URL}/api/batches/{lote}", headers=cabeceras, timeout=5)
            if r.status_code == 404:
                raise HTTPException(404, f"El lote {lote} no existe o no pertenece a tu empresa")
            r.raise_for_status()
        return usuario
    except requests.RequestException:
        raise HTTPException(502, "No se pudo verificar la sesion: backend no disponible")


# ---------------------------------------------------------------------- #
# Endpoints
# ---------------------------------------------------------------------- #
class Inicio(BaseModel):
    lote: str = Field(..., min_length=1, max_length=40)
    camara: Optional[str] = Field(None, max_length=300)


@app.get("/health")
def health(request: Request):
    est = request.app.state.estacion
    return {
        "status": "UP" if est else "DOWN",
        "service": "agroiq-edge",
        "modelLoaded": est is not None,
        "device": DISPOSITIVO,
        "error": request.app.state.error,
    }


@app.get("/estado")
def estado(request: Request):
    return estacion(request).estado()


@app.post("/iniciar")
def iniciar(datos: Inicio, request: Request, authorization: Optional[str] = Header(None)):
    est = estacion(request)
    token = extraer_token(authorization)

    fuente = (datos.camara or CAMARA_DEFECTO).strip()
    if not fuente:
        raise HTTPException(400, "Indica la URL de la camara (ej. http://192.168.0.9:8080/video)")
    if not fuente.startswith(ESQUEMAS_CAMARA):
        raise HTTPException(400, "La URL de la camara debe empezar con http://, https:// o rtsp://")

    usuario = validar_usuario(token, datos.lote)
    try:
        est.iniciar(lote=datos.lote, token=token, fuente_camara=fuente)
    except RuntimeError as ex:
        raise HTTPException(409, str(ex))
    log.info("Sesion iniciada por %s", usuario.get("email"))
    return est.estado()


@app.post("/detener")
def detener(request: Request, authorization: Optional[str] = Header(None)):
    est = estacion(request)
    validar_usuario(extraer_token(authorization))
    est.detener()
    return est.estado()


@app.post("/recalibrar")
def recalibrar(request: Request, authorization: Optional[str] = Header(None)):
    """Vuelve a tomar la referencia del fondo (el recuadro debe estar vacio)."""
    est = estacion(request)
    validar_usuario(extraer_token(authorization))
    est.recalibrar()
    return est.estado()

@app.get("/video")
async def video(request: Request):
    """
    Video MJPEG: una secuencia de JPEG que el navegador muestra en un <img>.
    Se envian como maximo ~15 cuadros por segundo.
    """
    est = estacion(request)

    async def generar():
        anterior = None
        while not await request.is_disconnected():
            jpeg = est.jpeg_actual()
            if jpeg is not None and jpeg is not anterior:
                anterior = jpeg
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n"
                       b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
            await asyncio.sleep(1 / 15)

    return StreamingResponse(
        generar(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )