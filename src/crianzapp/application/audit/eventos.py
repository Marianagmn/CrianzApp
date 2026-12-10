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
    CONTENT_EDIT = "content_edit"
    CONTENT_TRANSITION = "content_transition"
    CONTENT_UPLOAD = "content_upload"
    CONTENT_COMPLETE = "content_complete"
    DASHBOARD_READ = "dashboard_read"
    DASHBOARD_INDIVIDUAL = "dashboard_individual"
    DASHBOARD_EXPORT = "dashboard_export"
    ATTENDANCE_MARK = "attendance_mark"
    SAFETY_EMIT = "safety_emit"
    SAFETY_READ = "safety_read"
    SAFETY_TRANSITION = "safety_transition"
    SAFETY_ASSIGN = "safety_assign"
    SAFETY_ACKNOWLEDGE = "safety_acknowledge"
    SAFETY_CLOSE = "safety_close"
    RESEARCH_EXPORT_CREATE = "research_export_create"
    RESEARCH_EXPORT_DOWNLOAD = "research_export_download"
    RESEARCH_EXPORT_REVOKE = "research_export_revoke"
    WALL_POST = "wall_post"
    WALL_REPORT = "wall_report"
    WALL_APPROVE = "wall_approve"
    WALL_REJECT = "wall_reject"
    WALL_HIDE = "wall_hide"
    WALL_BLOCK = "wall_block"
    WALL_QUESTION = "wall_question"
    PRIVACY_REQUEST = "privacy_request"
    PRIVACY_REFER = "privacy_refer"
    SUPPORT_READ = "support_read"
    SUPPORT_CREATE = "support_create"
    SUPPORT_ASSIGN = "support_assign"
    SUPPORT_CLOSE = "support_close"


class Objeto(StrEnum):
    ACCOUNT = "account"
    SESSION = "session"
    CONSENT = "consent"
    GRANT = "grant"
    PARTICIPANT = "participant"
    CONTENT_VERSION = "content_version"
    CONTENT_ASSET = "content_asset"
    COHORT = "cohort"
    SAFETY_SIGNAL = "safety_signal"
    RESEARCH_EXPORT = "research_export"
    WALL_POST = "wall_post"
    PRIVACY_REQUEST = "privacy_request"
    SUPPORT_REQUEST = "support_request"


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
