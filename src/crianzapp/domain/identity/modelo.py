"""Valores de cuentas y credenciales independientes de Flask y PostgreSQL."""

import re
from dataclasses import dataclass, field
from uuid import UUID

_EMAIL_LOCAL = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
_EMAIL_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
PASSWORD_MAX = 128


@dataclass(frozen=True)
class Cuenta:
    id: UUID
    password_hash: str = field(repr=False)
    active: bool
    verified: bool

    @property
    def habilitada(self) -> bool:
        return self.active and self.verified


def normalizar_email(value: str) -> str:
    email = value.strip().lower()
    local, _, domain = email.partition("@")
    labels = domain.split(".")
    if (
        len(email) > 254
        or len(local) > 64
        or not _EMAIL_LOCAL.fullmatch(local)
        or len(labels) < 2
        or not all(_EMAIL_LABEL.fullmatch(label) for label in labels)
    ):
        raise ValueError("Correo inválido")
    return email


def validar_password(value: str) -> str:
    if not 15 <= len(value) <= PASSWORD_MAX or not value.isprintable():
        raise ValueError("La contraseña debe tener entre 15 y 128 caracteres imprimibles")
    return value


def token_valido(value: str) -> bool:
    return _TOKEN.fullmatch(value) is not None


@dataclass(frozen=True)
class SesionAutorizada:
    """Referencia interna para verificar de nuevo una sesión en la transacción."""

    account_id: UUID
    digest: str = field(repr=False)
    idle: int
