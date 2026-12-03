"""
Estabilizador de decisiones: una sola confirmacion por palta.

El modelo clasifica cada frame, pero una misma palta aparece en decenas de
frames seguidos. El estabilizador acumula votos mientras la palta esta en la
zona de inspeccion y emite UNA confirmacion por voto mayoritario. No vuelve a
confirmar hasta que la palta se retira (varios frames sin deteccion).

Estados:
  ESPERANDO  --(deteccion)-->  OBSERVANDO  --(N votos)-->  CONFIRMADA
      ^                            |                           |
      |                    (M frames sin deteccion:            |
      |                     se descarta, no confirma)          |
      +----------------------------+---------------------------+
                         (M frames sin deteccion)
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Tuple

ESPERANDO = "ESPERANDO"
OBSERVANDO = "OBSERVANDO"
CONFIRMADA = "CONFIRMADA"


@dataclass
class Confirmacion:
    categoria: str          # clase del modelo ganadora (ej. "Physical Damage")
    confianza: float        # promedio de confianza de los votos ganadores (0-1)
    votos: int              # votos de la categoria ganadora
    total_votos: int        # votos totales acumulados
    fecha_hora: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def a_dict(self) -> dict:
        return {
            "categoria": self.categoria,
            "confianza": round(self.confianza, 4),
            "votos": self.votos,
            "totalVotos": self.total_votos,
            "fechaHora": self.fecha_hora.isoformat(),
        }


class Estabilizador:
    def __init__(self, frames_confirmacion: int = 5, frames_ausencia: int = 8):
        """
        frames_confirmacion: votos necesarios para confirmar una palta.
        frames_ausencia: frames seguidos sin deteccion para dar la palta
                         por retirada.
        """
        if frames_confirmacion < 1 or frames_ausencia < 1:
            raise ValueError("Los parametros del estabilizador deben ser >= 1")
        self.frames_confirmacion = frames_confirmacion
        self.frames_ausencia = frames_ausencia
        self.reiniciar()

    # ------------------------------------------------------------------ #
    # API publica
    # ------------------------------------------------------------------ #
    def reiniciar(self):
        """Vuelve al estado inicial y borra la ultima confirmacion."""
        self.estado = ESPERANDO
        self._votos: List[Tuple[str, float]] = []
        self._ausencias = 0
        self.ultima: Optional[Confirmacion] = None

    @property
    def progreso(self) -> float:
        """Avance de la observacion actual, de 0 a 1 (para dibujar)."""
        if self.estado == CONFIRMADA:
            return 1.0
        if self.estado == ESPERANDO:
            return 0.0
        return min(len(self._votos) / self.frames_confirmacion, 1.0)

    def actualizar(self, categoria: Optional[str], confianza: float = 0.0) -> Optional[Confirmacion]:
        """
        Registra el resultado de un frame.

        categoria: clase detectada en la zona, o None si no hay palta
                   (o la confianza no alcanzo el minimo).
        confianza: confianza de esa deteccion (0-1).

        Devuelve una Confirmacion SOLO en el frame en que se confirma una
        palta nueva. En cualquier otro caso devuelve None.
        """
        # ---- Sin deteccion en este frame ----
        if categoria is None:
            if self.estado == ESPERANDO:
                return None
            self._ausencias += 1
            if self._ausencias >= self.frames_ausencia:
                # La palta se retiro (o la observacion se interrumpio)
                self.estado = ESPERANDO
                self._votos = []
                self._ausencias = 0
            return None

        # ---- Hay deteccion en este frame ----
        self._ausencias = 0

        if self.estado == ESPERANDO:
            self.estado = OBSERVANDO
            self._votos = []

        if self.estado == CONFIRMADA:
            # Es la misma palta que ya se confirmo: no se vuelve a contar
            return None

        # OBSERVANDO: acumular voto
        self._votos.append((categoria, confianza))
        if len(self._votos) < self.frames_confirmacion:
            return None

        # Suficientes votos: decidir por mayoria
        conteo = Counter(c for c, _ in self._votos)
        ganadora, votos = conteo.most_common(1)[0]
        confianzas = [conf for c, conf in self._votos if c == ganadora]

        self.ultima = Confirmacion(
            categoria=ganadora,
            confianza=sum(confianzas) / len(confianzas),
            votos=votos,
            total_votos=len(self._votos),
        )
        self.estado = CONFIRMADA
        self._votos = []
        return self.ultima