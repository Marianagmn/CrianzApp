"""Adaptador Argon2id y canal sintético en memoria, disponible solo en pruebas."""

import secrets
from dataclasses import dataclass, field
from functools import cache
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type


class Argon2id:
    def __init__(self) -> None:
        self._hasher = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=1, type=Type.ID)

    @property
    def dummy(self) -> str:
        return _dummy()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, encoded: str, password: str) -> bool:
        try:
            return self._hasher.verify(encoded, password)
        except (VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, encoded: str) -> bool:
        return self._hasher.check_needs_rehash(encoded)


@cache
def _dummy() -> str:
    return Argon2id().hash(secrets.token_urlsafe(32))


@dataclass
class CorreoSintetico:
    origin: str
    _messages: dict[tuple[str, str], str] = field(default_factory=dict, repr=False)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def send(self, email: str, purpose: str, token: str) -> None:
        path = "/verificar-correo" if purpose == "verify" else "/restablecer-clave"
        with self._lock:
            self._messages[email, purpose] = f"{self.origin}{path}#token={token}"

    def take(self, email: str, purpose: str) -> str:
        with self._lock:
            return self._messages.pop((email, purpose))
