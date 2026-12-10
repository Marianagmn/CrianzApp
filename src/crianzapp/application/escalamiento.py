"""Estados y mensajes de escalamiento del protocolo SUP-18 en borrador."""

from dataclasses import dataclass, field
from datetime import datetime, time, tzinfo
from enum import StrEnum

from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona

CATEGORIAS_RIESGO = frozenset({"autolesion", "riesgo_adulto", "abuso"})


class SenalNoDisponible(Exception):
    """No se pudo registrar la señal en la cola."""


class Transicion(StrEnum):
    ASIGNAR = "asignar"
    ATENDER = "atender"
    CERRAR = "cerrar"


@dataclass(frozen=True)
class Horario:
    inicio: time
    fin: time
    dias: frozenset[int]
    zona: tzinfo = field(default_factory=lambda: resolver_zona(ZONA_POR_DEFECTO))

    def incluye(self, instante: datetime) -> bool:
        local = instante.astimezone(self.zona)
        return local.weekday() in self.dias and self.inicio <= local.time() < self.fin


def aviso_escalamiento(registrada: bool, ahora: datetime, horario: Horario | None = None) -> str:
    if not registrada:
        return "La señal no quedó registrada. La atención humana no está confirmada."
    if horario is None:
        return "La señal quedó registrada. No hay horario de atención humana confirmado."
    if horario.incluye(ahora):
        return "La señal quedó en la cola de atención. El registro no confirma que alguien la haya revisado."
    return "La señal quedó registrada fuera del horario de revisión. No esperes esta cola si necesitas ayuda inmediata."
