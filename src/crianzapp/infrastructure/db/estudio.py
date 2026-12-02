"""Consultas acotadas por titularidad o por grant de participante."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.application.authorization.acceso import EstudioTx
from crianzapp.application.authorization.onboarding import Respuestas
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.authorization.modelo import Alcance, Grant, Recurso, Rol
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones
from crianzapp.infrastructure.db.identidad import sesion_vigente


class EstudioPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def transaction(self) -> Iterator[EstudioTx]:
        with self.engine.begin() as conn:
            yield TransaccionEstudio(conn)

    def denied(self, event: Evento) -> None:
        key = sha256(f"audit-study|{event.actor}|{event.action}".encode()).hexdigest()
        with self.engine.begin() as conn:
            attempts = conn.execute(
                text("""
                INSERT INTO identity_throttle (scope, attempts, expires_at)
                VALUES (:key, 1, clock_timestamp() + interval '1 minute')
                ON CONFLICT (scope) DO UPDATE SET
                    attempts = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                                    THEN 1 ELSE least(identity_throttle.attempts + 1, 10000) END,
                    expires_at = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                                      THEN EXCLUDED.expires_at ELSE identity_throttle.expires_at END
                RETURNING attempts
                """),
                {"key": key},
            ).scalar_one()
            if attempts == 1:
                insertar(conn, event)


class TransaccionEstudio:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def resource(self, session: SesionAutorizada, target: UUID | None, synthetic: bool) -> Recurso | None:
        actor = session.account_id
        params = {"actor": actor, "target": target, "synthetic": synthetic}
        account = self.conn.execute(
            text("""
            SELECT id FROM identity_account WHERE id = :actor AND active AND verified_at IS NOT NULL FOR UPDATE
            """),
            params,
        ).scalar_one_or_none()
        if account is None or not sesion_vigente(self.conn, session):
            return None
        bloquear_catalogo(self.conn)
        row = self.conn.execute(
            text("""
            WITH own AS (SELECT study_own_participant(:actor) AS id)
            SELECT p.id, p.study_id, p.cohort_id, coalesce(p.id = own.id, false) AS owner
            FROM study_participant p CROSS JOIN own
            WHERE p.active AND p.id = coalesce(CAST(:target AS uuid), own.id) AND
            (p.id = own.id OR EXISTS (
                SELECT 1 FROM role_grant g
                WHERE g.account_id = :actor AND g.role = 'facilitator'
                  AND g.study_id = p.study_id AND g.cohort_id = p.cohort_id AND g.participant_id = p.id
                  AND g.revoked_at IS NULL AND g.starts_at <= statement_timestamp()
                  AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
            ))
            """),
            params,
        ).one_or_none()
        if row is None:
            return None
        if row.owner:
            current = {
                v.purpose for v in elecciones(self.conn, actor, synthetic) if v.accepted and (synthetic or not v.draft)
            }
            consent = {Finalidad.SERVICE, Finalidad.RESEARCH} <= current
        else:
            consent = bool(
                self.conn.execute(
                    text("""
                SELECT study_facilitator_consent(:actor, :target, :synthetic)
                """),
                    params,
                ).scalar_one()
            )
        return Recurso(Alcance(row.study_id, row.cohort_id, row.id), row.owner, consent)

    def grants(self, actor: UUID, scope: Recurso) -> list[Grant]:
        rows = self.conn.execute(
            text("""
            SELECT id, account_id, role, study_id, cohort_id, participant_id, starts_at, ends_at, revoked_at
            FROM role_grant WHERE account_id = :actor AND study_id = :study AND cohort_id = :cohort
              AND participant_id = :participant AND revoked_at IS NULL AND starts_at <= statement_timestamp()
              AND (ends_at IS NULL OR ends_at > statement_timestamp())
            ORDER BY role, id
            """),
            {
                "actor": actor,
                "study": scope.scope.study_id,
                "cohort": scope.scope.cohort_id,
                "participant": scope.scope.participant_id,
            },
        )
        return [
            Grant(
                r.id,
                r.account_id,
                Rol(r.role),
                r.study_id,
                r.cohort_id,
                r.participant_id,
                r.starts_at,
                r.ends_at,
                r.revoked_at,
            )
            for r in rows
        ]

    def onboarding(self, participant: UUID) -> Respuestas | None:
        row = self.conn.execute(
            text("""
            SELECT schema_version, answers FROM study_onboarding WHERE participant_id = :participant
            """),
            {"participant": participant},
        ).one_or_none()
        return Respuestas(row.schema_version, row.answers) if row else None

    def guardar(self, participant: UUID, version: str, answers: dict[str, str]) -> None:
        self.conn.execute(
            text("""
            INSERT INTO study_onboarding (participant_id, schema_version, answers)
            VALUES (:participant, :version, CAST(:answers AS jsonb))
            ON CONFLICT (participant_id) DO UPDATE SET schema_version = EXCLUDED.schema_version,
                 answers = EXCLUDED.answers, updated_at = clock_timestamp()
            """),
            {"participant": participant, "version": version, "answers": json.dumps(answers)},
        )

    def audit(self, event: Evento) -> None:
        insertar(self.conn, event)


class OperadorGrants:
    """Operaciones de mantenimiento ejecutadas mediante el rol propietario del esquema."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def asignar(
        self,
        account: UUID,
        role: Rol,
        study: UUID | None,
        cohort: UUID | None,
        participant: UUID | None,
        start: datetime,
        end: datetime | None,
        reason: str,
        request: UUID,
    ) -> UUID:
        grant = uuid4()
        with self.engine.begin() as conn:
            conn.execute(text("SELECT id FROM identity_account WHERE id = :id FOR UPDATE"), {"id": account})
            conn.execute(
                text("""
                INSERT INTO role_grant (id, account_id, role, study_id, cohort_id, participant_id,
                                        starts_at, ends_at, reason_code)
                VALUES (:id, :actor, :role, :study, :cohort, :participant, :start, :end, :reason)
                """),
                {
                    "id": grant,
                    "actor": account,
                    "role": role.value,
                    "study": study,
                    "cohort": cohort,
                    "participant": participant,
                    "start": start,
                    "end": end,
                    "reason": reason,
                },
            )
            self._revocar_sesiones(conn, account, request)
            insertar(conn, Evento(Accion.GRANT_ASSIGN, Objeto.GRANT, None, request, grant, "db_maintenance"))
        return grant

    def revocar(self, grant: UUID, request: UUID) -> bool:
        with self.engine.begin() as conn:
            account = conn.execute(
                text("""
                SELECT account_id FROM role_grant WHERE id = :id AND revoked_at IS NULL
                """),
                {"id": grant},
            ).scalar_one_or_none()
            if account is None:
                return False
            conn.execute(text("SELECT id FROM identity_account WHERE id = :id FOR UPDATE"), {"id": account})
            role = conn.execute(
                text("""
                UPDATE role_grant SET revoked_at = clock_timestamp()
                WHERE id = :id AND revoked_at IS NULL RETURNING role
                """),
                {"id": grant},
            ).scalar_one_or_none()
            if role is None:
                return False
            self._revocar_sesiones(conn, account, request)
            insertar(conn, Evento(Accion.GRANT_REVOKE, Objeto.GRANT, None, request, grant, "db_maintenance"))
            return True

    @staticmethod
    def _revocar_sesiones(conn: Connection, account: UUID, request: UUID) -> None:
        conn.execute(text("DELETE FROM identity_session WHERE account_id = :id"), {"id": account})
        insertar(conn, Evento(Accion.SESSION_REVOCATION, Objeto.ACCOUNT, None, request, account, "db_maintenance"))
