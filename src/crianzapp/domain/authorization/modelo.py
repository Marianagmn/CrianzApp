"""Roles, permisos y alcances del estudio."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Rol(StrEnum):
    CAREGIVER = "caregiver"
    FACILITATOR = "facilitator"
    RESEARCHER = "researcher"
    TECHNICAL_ADMIN = "technical_admin"
    CONTENT_EDITOR = "content_editor"
    CONTENT_REVIEWER = "content_reviewer"
    CONTENT_PUBLISHER = "content_publisher"
    STUDY_OPERATOR = "study_operator"
    MODERATOR = "moderator"


class Permiso(StrEnum):
    PARTICIPANT_READ = "participant_read"
    ONBOARDING_READ = "onboarding_read"
    ONBOARDING_WRITE = "onboarding_write"
    PROGRAM_SESSIONS_READ = "program_sessions_read"


@dataclass(frozen=True)
class Alcance:
    study_id: UUID
    cohort_id: UUID
    participant_id: UUID


@dataclass(frozen=True)
class Grant:
    id: UUID
    account_id: UUID
    role: Rol
    study_id: UUID | None
    cohort_id: UUID | None
    participant_id: UUID | None
    starts_at: datetime
    ends_at: datetime | None
    revoked_at: datetime | None

    def cubre(self, actor: UUID, scope: Alcance, now: datetime) -> bool:
        return (
            self.account_id == actor
            and self.revoked_at is None
            and self.starts_at <= now
            and (self.ends_at is None or now < self.ends_at)
            and self.study_id == scope.study_id
            and self.cohort_id == scope.cohort_id
            and self.participant_id == scope.participant_id
        )


@dataclass(frozen=True)
class Recurso:
    scope: Alcance
    owner: bool
    consent: bool


PERMISOS = {
    Rol.CAREGIVER: frozenset(Permiso),
    Rol.FACILITATOR: frozenset((Permiso.PARTICIPANT_READ, Permiso.PROGRAM_SESSIONS_READ)),
}


def evaluar(actor: UUID, permission: Permiso, resource: Recurso, grants: list[Grant], now: datetime) -> Rol | None:
    if not resource.consent:
        return None
    for grant in grants:
        if grant.role is Rol.CAREGIVER and not resource.owner:
            continue
        if permission in PERMISOS.get(grant.role, ()) and grant.cubre(actor, resource.scope, now):
            return grant.role
    return None
