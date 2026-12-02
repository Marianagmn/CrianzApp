"""Boosters por WhatsApp: puertos de la página de aterrizaje (S13, RC-13, RC-19.4).

El enlace firmado con HMAC y expiración es de Julián (`docs/seguridad/enlaces-firmados.md`):
el token no lleva identidad. Aquí solo se define lo que la página necesita: verificar el
token y registrar el clic para el tablero (RC-19.4).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DestinoBooster:
    booster_id: str  # identificador opaco del envío, no de la persona
    modulo_slug: str


class VerificadorEnlaces(Protocol):
    def verificar(self, token: str) -> DestinoBooster | None:
        """None si el token es inválido, fue manipulado o venció."""
        ...


class RegistroClics(Protocol):
    def registrar(self, booster_id: str) -> None: ...
