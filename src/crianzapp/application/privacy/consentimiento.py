"""Política de vigencia y finalidades del consentimiento."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class Finalidad(StrEnum):
    SERVICE = "service"
    RESEARCH = "research"
    CONTACT = "contact"
    WHATSAPP = "whatsapp"


@dataclass(frozen=True)
class Eleccion:
    purpose: Finalidad
    version: str
    text_ref: str
    draft: bool
    accepted: bool


class VersionNoVigente(Exception):
    pass


class CuentaNoDisponible(Exception):
    pass


class ConsentimientosStore(Protocol):
    def choices(self, account: UUID) -> list[Eleccion]: ...
    def record(self, account: UUID, purpose: Finalidad, version: str, accepted: bool, channel: str) -> None: ...


class Consentimiento:
    def __init__(self, store: ConsentimientosStore, *, synthetic: bool) -> None:
        self.store = store
        self.synthetic = synthetic

    def choices(self, account: UUID) -> list[Eleccion]:
        return [choice for choice in self.store.choices(account) if self.synthetic or not choice.draft]

    def decidir(self, account: UUID, purpose: Finalidad, version: str, accepted: bool, channel: str) -> None:
        if not any(choice.purpose == purpose and choice.version == version for choice in self.choices(account)):
            raise VersionNoVigente
        self.store.record(account, purpose, version, accepted, channel)

    def vigente(self, account: UUID, purpose: Finalidad) -> bool:
        if purpose is Finalidad.WHATSAPP:
            return False  # Registro de preferencia sintética sin activación del canal.
        return any(choice.purpose == purpose and choice.accepted for choice in self.choices(account))
