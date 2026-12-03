"""Muro de conexión: publicaciones, reacciones y avatares anónimos (S13, RC-18, ADR-008).

Reglas que viven aquí (Mariana):
- Solo se muestra lo **aprobado** (pre-moderación, SUP-11): `visibles()` es el único
  camino para armar el feed.
- Texto plano de hasta 500 caracteres; la plantilla lo escapa.
- Reacciones cerradas (sin comentarios libres en v1) y sin contadores por persona.
- El avatar del modo anónimo sale de una **semilla aleatoria de la publicación**,
  nunca de la cuenta, así que dos publicaciones anónimas no se pueden enlazar por el
  dibujo.

La moderación (aprobar, rechazar, reportes, bloqueo), el seudónimo, el rate limit y la
sanitización son de Julián.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

MAX_CARACTERES = 500
REACCIONES = {"apoyo": "Te acompaño", "identifica": "Me identifico", "gracias": "Gracias por compartir"}
TIPOS = {"historia": "Historia", "victoria": "Pequeña victoria", "respuesta": "Respuesta a la pregunta de la semana"}


class Estado(StrEnum):
    PENDIENTE = "pendiente"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"
    OCULTA = "oculta"


class PublicacionInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Publicacion:
    id: str
    tipo: str
    texto: str
    anonima: bool
    alias: str | None  # seudónimo del muro (Julián); None si es anónima
    semilla_avatar: str  # aleatoria por publicación
    estado: Estado
    creada_en: datetime
    reacciones: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.tipo not in TIPOS:
            raise PublicacionInvalida("Tipo de publicación desconocido.")
        if not self.texto.strip() or len(self.texto) > MAX_CARACTERES:
            raise PublicacionInvalida(f"El texto debe tener entre 1 y {MAX_CARACTERES} caracteres.")
        if self.anonima and self.alias is not None:
            raise PublicacionInvalida("Una publicación anónima no lleva alias.")
        if not set(self.reacciones) <= set(REACCIONES):
            raise PublicacionInvalida("Reacción desconocida.")

    @property
    def firma(self) -> str:
        return "Anónimo" if self.anonima or not self.alias else self.alias


@dataclass(frozen=True)
class PreguntaSemanal:
    semana: int
    texto: str


def visibles(publicaciones: Iterable[Publicacion]) -> list[Publicacion]:
    """El feed: solo aprobadas, de la más reciente a la más antigua."""
    return sorted((p for p in publicaciones if p.estado is Estado.APROBADA), key=lambda p: p.creada_en, reverse=True)


@dataclass(frozen=True)
class Avatar:
    forma: str  # circulo | cuadrado | triangulo | rombo
    tono: int  # 1..5 (clases de color del sistema de diseño)
    rotacion: int
    puntos: tuple[tuple[int, int], ...]


def avatar(semilla: str) -> Avatar:
    """Avatar geométrico determinista a partir de la semilla de la publicación (no de la cuenta)."""
    resumen = hashlib.sha256(semilla.encode()).digest()
    formas = ("circulo", "cuadrado", "triangulo", "rombo")
    puntos = tuple((8 + resumen[4 + i] % 24, 8 + resumen[8 + i] % 24) for i in range(3))
    return Avatar(formas[resumen[0] % 4], 1 + resumen[1] % 5, (resumen[2] % 4) * 15, puntos)
