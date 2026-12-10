"""Vocabulario acotado de eventos de seguridad."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class Accion(StrEnum):
    LOGIN = "login"
    LOGIN_LIMIT = "login_limit"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    VERIFY = "verify"
    RECOVERY = "recovery"
    RESET = "reset"
    CREDENTIAL_CHANGE = "credential_change"
    SESSION_REVOCATION = "session_revocation"
    CONSENT_ACCEPT = "consent_accept"
    CONSENT_WITHDRAW = "consent_withdraw"
    GRANT_ASSIGN = "grant_assign"
    GRANT_REVOKE = "grant_revoke"
    PARTICIPANT_READ = "participant_read"
    ONBOARDING_READ = "onboarding_read"
    ONBOARDING_WRITE = "onboarding_write"
    PROGRAM_SESSIONS_READ = "program_sessions_read"
    ENROLL = "enroll"
    WITHDRAW = "withdraw"
    TRANSFER = "transfer"


class Objeto(StrEnum):
    ACCOUNT = "account"
    SESSION = "session"
    CONSENT = "consent"
    GRANT = "grant"
    PARTICIPANT = "participant"


class Motivo(StrEnum):
    OUT_OF_SCOPE = "out_of_scope"
    CREDENTIAL_REJECTED = "credential_rejected"
    RATE_LIMIT = "rate_limit"


@dataclass(frozen=True)
class Evento:
    action: Accion
    object_kind: Objeto
    actor: UUID | None
    request_id: UUID
    object_id: UUID | None = None
    effective_role: str | None = None
    reason: Motivo | None = None
