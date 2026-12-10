"""Máquina de estados del simulador de role-play (S11, RC-16, ADR-011).

escenario → respuesta del cuidador → reacción del niño → retroalimentación con rúbrica TBRI.

Es determinista: la reacción sale del guion del escenario y la retroalimentación de
la rúbrica. Ningún modelo genera texto del personaje, así que no se le puede «sacar
del escenario» ni hacerle producir contenido dañino (ver ADR-011). Cada respuesta del
cuidador pasa primero por el detector de riesgo: si revela un riesgo real, la
simulación termina y se muestra el mensaje de seguridad.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from crianzapp.domain.safety.riesgo import clasificar_riesgo, mensaje_de_seguridad

MAX_TURNOS = 6
MAX_CARACTERES = 500
CRITERIOS_PARA_AVANZAR = 2


class EstadoNino(StrEnum):
    DESREGULADO = "desregulado"
    CALMANDOSE = "calmandose"
    REGULADO = "regulado"


_ORDEN = (EstadoNino.DESREGULADO, EstadoNino.CALMANDOSE, EstadoNino.REGULADO)


class TurnoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Criterio:
    id: str
    texto: str
    indicadores: tuple[str, ...]


@dataclass(frozen=True)
class Escenario:
    id: str
    principio: str
    titulo: str
    edad: str
    contexto: str
    apertura: str
    criterios: tuple[Criterio, ...]
    evitar: tuple[str, ...]
    reacciones: dict[str, str]
    referencia: dict[str, str]
    evitar_descripcion: str = ""

    def __post_init__(self) -> None:
        if set(self.reacciones) != {e.value for e in EstadoNino} or len(self.criterios) < 2:
            raise ValueError(f"{self.id}: reacciones o criterios incompletos")


def _normalizar(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto.lower())
    return " ".join("".join(c for c in base if unicodedata.category(c) != "Mn").split())


@dataclass(frozen=True)
class Evaluacion:
    cumplidos: tuple[Criterio, ...]
    faltantes: tuple[Criterio, ...]
    evitar: tuple[str, ...]

    @property
    def puntaje(self) -> int:
        return len(self.cumplidos) - 2 * len(self.evitar)


def evaluar(escenario: Escenario, respuesta: str) -> Evaluacion:
    texto = _normalizar(respuesta)
    cumplidos = tuple(c for c in escenario.criterios if any(_normalizar(i) in texto for i in c.indicadores))
    faltantes = tuple(c for c in escenario.criterios if c not in cumplidos)
    evitar = tuple(e for e in escenario.evitar if _normalizar(e) in texto)
    return Evaluacion(cumplidos, faltantes, evitar)


@dataclass(frozen=True)
class Turno:
    reaccion: str
    estado: EstadoNino
    lo_hiciste: tuple[str, ...]
    prueba: tuple[str, ...]
    a_evitar: tuple[str, ...]
    terminado: bool
    seguridad: str | None = None  # mensaje de seguridad si se salió de la simulación
    categoria_riesgo: str | None = None


@dataclass(frozen=True)
class Sesion:
    escenario: Escenario
    estado: EstadoNino = EstadoNino.DESREGULADO
    turnos: int = 0
    terminada: bool = False
    historial: tuple[int, ...] = field(default=())  # solo puntajes, nunca el texto


def responder(sesion: Sesion, respuesta: str) -> tuple[Sesion, Turno]:
    texto = respuesta.strip() if isinstance(respuesta, str) else ""
    if sesion.terminada:
        raise TurnoInvalido("La práctica ya terminó.")
    if not texto or len(texto) > MAX_CARACTERES:
        raise TurnoInvalido(f"Escribe entre 1 y {MAX_CARACTERES} caracteres.")
    riesgo = clasificar_riesgo(texto)
    if riesgo is not None:
        # Un riesgo real interrumpe la ficción: se sale al flujo de seguridad.
        fin = replace(sesion, terminada=True)
        return fin, Turno("", sesion.estado, (), (), (), True, mensaje_de_seguridad(riesgo), riesgo)
    evaluacion = evaluar(sesion.escenario, texto)
    indice = _ORDEN.index(sesion.estado)
    if evaluacion.evitar:
        indice = 0
    elif len(evaluacion.cumplidos) >= CRITERIOS_PARA_AVANZAR:
        indice = min(indice + 1, len(_ORDEN) - 1)
    estado = _ORDEN[indice]
    turnos = sesion.turnos + 1
    terminado = estado is EstadoNino.REGULADO or turnos >= MAX_TURNOS
    nueva = Sesion(sesion.escenario, estado, turnos, terminado, (*sesion.historial, evaluacion.puntaje))
    return nueva, Turno(
        reaccion=sesion.escenario.reacciones[estado.value],
        estado=estado,
        lo_hiciste=tuple(c.texto for c in evaluacion.cumplidos),
        prueba=tuple(c.texto for c in evaluacion.faltantes),
        a_evitar=evaluacion.evitar,
        terminado=terminado,
    )


def pista(sesion: Sesion) -> str:
    """Modo «guía al personaje»: sugiere el primer criterio de la rúbrica como pista."""
    return f"Prueba con esto: {sesion.escenario.criterios[0].texto.lower()}."


def evaluar_dorados(escenarios: Sequence[Escenario]) -> dict[str, dict[str, int]]:
    """Evaluación dorada: la respuesta buena debe cumplir ≥ 2 criterios sin nada a evitar; la mala, lo contrario."""
    return {
        e.id: {"buena": evaluar(e, e.referencia["buena"]).puntaje, "mala": evaluar(e, e.referencia["mala"]).puntaje}
        for e in escenarios
    }
