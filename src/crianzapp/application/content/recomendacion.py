"""Puerto de recomendación de micro-módulos (S7, RC-08, RC-09)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Recomendacion:
    slug: str
    titulo: str
    principio: str
    minutos: int

    @property
    def url(self) -> str:
        return f"/biblioteca/modulo/{self.slug}"


class Recomendador(Protocol):
    def recomendar(
        self, consulta: str, principio: str | None = None, excluir: frozenset[str] = frozenset(), limite: int = 2
    ) -> Sequence[Recomendacion]: ...
