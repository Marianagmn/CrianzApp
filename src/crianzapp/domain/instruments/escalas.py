"""Motor de instrumentos: definición declarativa y puntuación (S10, RC-21).

Cada instrumento se describe en `recursos/instrumentos/<codigo>.yaml` (como la
caracterización de S4): ítems, rango de respuesta, ítems inversos, subescalas y
método de puntuación. El cálculo vive aquí, en el dominio, sin Flask ni base de
datos. Cuándo se aplica cada escala (pre, post, seguimiento), el consentimiento y
el export son de Julián.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import mean

METODOS = frozenset({"sus", "nps", "promedio", "porcentaje_maximo"})
_CODIGO = re.compile(r"[a-z][a-z0-9_]{1,30}")


class InstrumentoInvalido(ValueError):
    pass


class RespuestaInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    id: str
    texto: str
    inverso: bool = False


@dataclass(frozen=True)
class Instrumento:
    codigo: str
    nombre: str
    version: str
    metodo: str
    minimo: int
    maximo: int
    anclas: tuple[str, str]
    items: tuple[Item, ...]
    subescalas: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    borrador: bool = True
    fuente: str = ""
    licencia: str = ""

    def __post_init__(self) -> None:
        if not _CODIGO.fullmatch(self.codigo) or self.metodo not in METODOS or not self.items:
            raise InstrumentoInvalido(f"{self.codigo}: código, método o ítems inválidos")
        if self.minimo >= self.maximo:
            raise InstrumentoInvalido(f"{self.codigo}: rango inválido")
        ids = [i.id for i in self.items]
        if len(ids) != len(set(ids)):
            raise InstrumentoInvalido(f"{self.codigo}: ítems repetidos")
        for nombre, miembros in self.subescalas.items():
            if not set(miembros) <= set(ids):
                raise InstrumentoInvalido(f"{self.codigo}: la subescala {nombre} usa ítems inexistentes")
        if self.metodo == "sus" and (len(self.items) != 10 or (self.minimo, self.maximo) != (1, 5)):
            raise InstrumentoInvalido("SUS: 10 ítems de 1 a 5")
        if self.metodo == "nps" and (len(self.items) != 1 or (self.minimo, self.maximo) != (0, 10)):
            raise InstrumentoInvalido("NPS: 1 ítem de 0 a 10")

    def validar(self, respuestas: Mapping[str, object]) -> dict[str, int]:
        """Todas las respuestas, enteras y en rango; nada más (sin campos libres)."""
        if set(respuestas) != {i.id for i in self.items}:
            raise RespuestaInvalida("Faltan ítems o sobran campos.")
        limpias = {}
        for clave, valor in respuestas.items():
            if not isinstance(valor, int) or isinstance(valor, bool) or not self.minimo <= valor <= self.maximo:
                raise RespuestaInvalida(f"{clave}: fuera de rango")
            limpias[clave] = valor
        return limpias


@dataclass(frozen=True)
class Puntaje:
    total: float
    subescalas: Mapping[str, float]


def _directo(instrumento: Instrumento, item: Item, valor: int) -> int:
    return instrumento.maximo + instrumento.minimo - valor if item.inverso else valor


def puntuar(instrumento: Instrumento, respuestas: Mapping[str, object]) -> Puntaje:
    valores = instrumento.validar(respuestas)
    if instrumento.metodo == "sus":
        # Brooke (1996): impares aportan (x - 1); pares, (5 - x); la suma se multiplica por 2,5 (0-100).
        suma = sum(
            (valores[item.id] - 1) if posicion % 2 == 0 else (5 - valores[item.id])
            for posicion, item in enumerate(instrumento.items)
        )
        return Puntaje(round(suma * 2.5, 1), {})
    if instrumento.metodo == "nps":
        # Una sola persona: promotora (9-10) = 100, pasiva (7-8) = 0, detractora (0-6) = -100.
        valor = next(iter(valores.values()))
        return Puntaje(100.0 if valor >= 9 else 0.0 if valor >= 7 else -100.0, {})
    directos = {item.id: _directo(instrumento, item, valores[item.id]) for item in instrumento.items}
    subescalas = {
        nombre: round(mean(directos[i] for i in miembros), 2) for nombre, miembros in instrumento.subescalas.items()
    }
    total = mean(directos.values())
    if instrumento.metodo == "porcentaje_maximo":
        total = 100 * (total - instrumento.minimo) / (instrumento.maximo - instrumento.minimo)
    return Puntaje(round(total, 2), subescalas)


def nps_de_grupo(valores: Sequence[int]) -> float | None:
    """NPS estándar: % promotores (9-10) menos % detractores (0-6), de -100 a 100."""
    if not valores:
        return None
    promotores = sum(v >= 9 for v in valores)
    detractores = sum(v <= 6 for v in valores)
    return round(100 * (promotores - detractores) / len(valores), 1)
