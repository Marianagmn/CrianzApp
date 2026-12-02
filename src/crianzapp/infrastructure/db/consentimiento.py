"""Historial de consentimiento en PostgreSQL."""

from collections.abc import Callable
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.application.privacy.consentimiento import CuentaNoDisponible, Eleccion, Finalidad, VersionNoVigente
from crianzapp.infrastructure.db.auditoria import insertar


def elecciones(conn: Connection, account: UUID) -> list[Eleccion]:
    rows = conn.execute(
        text("""
        SELECT v.purpose, v.version, v.text_ref, v.draft,
               coalesce(r.version = v.version AND r.accepted, false) AS accepted
        FROM consent_version v
        LEFT JOIN LATERAL (
            SELECT version, accepted FROM consent_record
            WHERE account_id = :account AND purpose = v.purpose
            ORDER BY position DESC LIMIT 1
        ) r ON true
        WHERE v.current_version ORDER BY v.purpose
        """),
        {"account": account},
    )
    return [Eleccion(Finalidad(r.purpose), r.version, r.text_ref, r.draft, r.accepted) for r in rows]


class ConsentimientosPostgres:
    def __init__(self, engine: Engine, correlation: Callable[[], UUID]) -> None:
        self.engine = engine
        self.correlation = correlation

    def choices(self, account: UUID) -> list[Eleccion]:
        with self.engine.connect() as conn:
            return elecciones(conn, account)

    def record(self, account: UUID, purpose: Finalidad, version: str, accepted: bool, channel: str) -> None:
        params = {"account": account, "purpose": purpose.value, "version": version}
        with self.engine.begin() as conn:
            owner = conn.execute(
                text("""
                SELECT id FROM identity_account
                WHERE id = :account AND active AND verified_at IS NOT NULL FOR UPDATE
                """),
                params,
            ).scalar_one_or_none()
            if owner is None:
                raise CuentaNoDisponible
            current = conn.execute(
                text("""
                SELECT version FROM consent_version WHERE purpose = :purpose AND current_version
                """),
                params,
            ).scalar_one_or_none()
            if current != version:
                raise VersionNoVigente
            record_id = uuid4()
            inserted = conn.execute(
                text("""
                INSERT INTO consent_record (id, account_id, actor_id, purpose, version, accepted, channel)
                SELECT :id, :account, :account, :purpose, :version, :accepted, :channel
                WHERE NOT EXISTS (
                    SELECT 1 FROM (
                        SELECT version, accepted FROM consent_record
                        WHERE account_id = :account AND purpose = :purpose
                        ORDER BY position DESC LIMIT 1
                    ) last WHERE last.version = :version AND last.accepted = :accepted
                )
                RETURNING id
                """),
                {**params, "id": record_id, "accepted": accepted, "channel": channel},
            ).scalar_one_or_none()
            if inserted is not None:
                action = Accion.CONSENT_ACCEPT if accepted else Accion.CONSENT_WITHDRAW
                insertar(conn, Evento(action, Objeto.CONSENT, account, self.correlation(), record_id))
