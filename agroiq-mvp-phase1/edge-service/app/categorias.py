"""
Categorias de la estacion de inspeccion (edge-service).

Relaciona cada clase del modelo YOLO (avocado.pt) con:
  - el codigo de categoria del backend de AgroIQ (dm, dp, pl, cp, ox),
  - si es merma u optima,
  - el destino de valorizacion (catalogo de la web),
  - los colores para el video (OpenCV) y para el panel de la web.

Clases del modelo (GET /model/info del ai-service):
  0: Black or Brown Spots   1: Good   2: Physical Damage   3: Suffocation

IMPORTANTE: las claves de CATEGORIAS deben coincidir EXACTAMENTE con los
nombres de clase del modelo, incluidas mayusculas y espacios.
"""

from dataclasses import asdict, dataclass
from typing import Optional


@dataclass(frozen=True)
class Categoria:
    clase_modelo: str              # nombre de la clase en avocado.pt
    clave: str                     # identificador corto para la web y el estado
    codigo_web: Optional[str]      # categoria del backend (None si no existe)
    nombre: str                    # nombre para la web (admite tildes)
    etiqueta_video: str            # texto para el video (sin tildes: cv2.putText no las dibuja)
    es_merma: bool
    destino: str                   # destino de valorizacion
    color_web: str                 # color hexadecimal del panel en la web
    color_bgr: tuple               # color BGR para dibujar en el video


CATEGORIAS = {
    "Black or Brown Spots": Categoria(
        clase_modelo="Black or Brown Spots",
        clave="dano_piel",
        codigo_web="dp",
        nombre="Daño de piel",
        etiqueta_video="DANO DE PIEL",
        es_merma=True,
        destino="Aceite de palta",
        color_web="#E0A100",
        color_bgr=(0, 161, 224),
    ),
    "Physical Damage": Categoria(
        clase_modelo="Physical Damage",
        clave="dano_mecanico",
        codigo_web="dm",
        nombre="Daño mecánico",
        etiqueta_video="DANO MECANICO",
        es_merma=True,
        destino="Aceite de palta",
        color_web="#D64545",
        color_bgr=(69, 69, 214),
    ),
    "Suffocation": Categoria(
        clase_modelo="Suffocation",
        clave="asfixia",
        codigo_web=None,           # el backend no tiene esta categoria: el supervisor la reclasifica
        nombre="Asfixia",
        etiqueta_video="ASFIXIA",
        es_merma=True,
        destino="Por definir (revisión del supervisor)",
        color_web="#8E5BB5",
        color_bgr=(181, 91, 142),
    ),
    "Good": Categoria(
        clase_modelo="Good",
        clave="optima",
        codigo_web="ox",
        nombre="Óptima",
        etiqueta_video="OPTIMA",
        es_merma=False,
        destino="Reclasificación a exportación",
        color_web="#3E9B4F",
        color_bgr=(79, 155, 62),
    ),
}

# Orden en que se muestran las secciones en el panel de la web
ORDEN_PANEL = ["Physical Damage", "Black or Brown Spots", "Suffocation", "Good"]


def obtener(clase_modelo: str) -> Categoria:
    """Devuelve la categoria de una clase del modelo."""
    if clase_modelo not in CATEGORIAS:
        raise KeyError(
            f"La clase '{clase_modelo}' no existe en CATEGORIAS. "
            f"Clases validas: {list(CATEGORIAS)}"
        )
    return CATEGORIAS[clase_modelo]


def verificar_modelo(nombres_modelo) -> list:
    """
    Compara las clases del modelo con CATEGORIAS.
    Devuelve la lista de clases del modelo que no tienen categoria.
    'nombres_modelo' es model.names de Ultralytics (dict o lista).
    """
    if isinstance(nombres_modelo, dict):
        nombres = list(nombres_modelo.values())
    else:
        nombres = list(nombres_modelo)
    return [n for n in nombres if n not in CATEGORIAS]


def catalogo_panel() -> list:
    """Lista de categorias, en orden, para que la web dibuje el panel."""
    salida = []
    for clase in ORDEN_PANEL:
        datos = asdict(CATEGORIAS[clase])
        datos.pop("color_bgr")     # solo lo usa OpenCV; la web no lo necesita
        salida.append(datos)
    return salida