"""Política de vigencia y finalidades del consentimiento."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from crianzapp.domain.identity.modelo import SesionAutorizada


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
    content: str
    content_sha256: str
    language: str
    published_at: datetime | None
    evidence_legacy: bool
    prior_acceptance_version: str | None


class VersionNoVigente(Exception):
    pass


class CuentaNoDisponible(Exception):
    pass


class ConsentimientosStore(Protocol):
    def choices(self, account: UUID, synthetic: bool) -> list[Eleccion]: ...
    def record(
        self,
        session: SesionAutorizada,
        purpose: Finalidad,
        version: str,
        accepted: bool,
        channel: str,
        synthetic: bool,
    ) -> None: ...


class Consentimiento:
    def __init__(self, store: ConsentimientosStore, *, synthetic: bool) -> None:
        self.store = store
        self.synthetic = synthetic

    def choices(self, account: UUID) -> list[Eleccion]:
        return self.store.choices(account, self.synthetic)

    def decidir(
        self,
        session: SesionAutorizada,
        purpose: Finalidad,
        version: str,
        accepted: bool,
        channel: str,
    ) -> None:
        self.store.record(session, purpose, version, accepted, channel, self.synthetic)

    def vigente(self, account: UUID, purpose: Finalidad) -> bool:
        if purpose is Finalidad.WHATSAPP:
            return False  # Registro de preferencia sintética sin activación del canal.
        return any(choice.purpose == purpose and choice.accepted for choice in self.choices(account))
