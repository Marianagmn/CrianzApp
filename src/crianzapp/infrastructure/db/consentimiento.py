"""Historial de consentimiento en PostgreSQL."""

from collections.abc import Callable
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.application.privacy.consentimiento import CuentaNoDisponible, Eleccion, Finalidad, VersionNoVigente
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.identidad import sesion_vigente


def bloquear_catalogo(conn: Connection) -> None:
    conn.execute(text("SELECT pg_advisory_xact_lock_shared(1395866627, 1)"))


def elecciones(conn: Connection, account: UUID, synthetic: bool) -> list[Eleccion]:
    rows = conn.execute(
        text("""
        SELECT v.purpose, v.version, v.text_ref, v.draft,
               coalesce(r.version = v.version AND r.accepted, false) AS accepted,
               v.content, v.content_sha256, v.language, v.published_at, v.evidence_legacy,
               CASE WHEN r.accepted THEN r.version END AS prior_acceptance_version
        FROM consent_version v
        LEFT JOIN LATERAL (
            SELECT r.version, r.accepted FROM consent_record r
            JOIN consent_version historic ON historic.purpose = r.purpose AND historic.version = r.version
            WHERE r.account_id = :account AND r.purpose = v.purpose AND (:synthetic OR NOT historic.draft)
            ORDER BY position DESC LIMIT 1
        ) r ON true
        WHERE v.current_version AND (:synthetic OR NOT v.draft) ORDER BY v.purpose
        """),
        {"account": account, "synthetic": synthetic},
    )
    return [
        Eleccion(
            Finalidad(r.purpose),
            r.version,
            r.text_ref,
            r.draft,
            r.accepted,
            r.content,
            r.content_sha256,
            r.language,
            r.published_at,
            r.evidence_legacy,
            r.prior_acceptance_version,
        )
        for r in rows
    ]


class ConsentimientosPostgres:
    def __init__(self, engine: Engine, correlation: Callable[[], UUID]) -> None:
        self.engine = engine
        self.correlation = correlation

    def choices(self, account: UUID, synthetic: bool) -> list[Eleccion]:
        with self.engine.connect() as conn:
            return elecciones(conn, account, synthetic)

    def record(
        self,
        session: SesionAutorizada,
        purpose: Finalidad,
        version: str,
        accepted: bool,
        channel: str,
        synthetic: bool,
    ) -> None:
        params = {"account": session.account_id, "purpose": purpose.value, "synthetic": synthetic}
        with self.engine.begin() as conn:
            owner = conn.execute(
                text("""
                SELECT id FROM identity_account
                WHERE id = :account AND active AND verified_at IS NOT NULL FOR UPDATE
                """),
                params,
            ).scalar_one_or_none()
            if owner is None or not sesion_vigente(conn, session):
                raise CuentaNoDisponible
            bloquear_catalogo(conn)
            current = conn.execute(
                text("""
                SELECT version FROM consent_version
                WHERE purpose = :purpose AND current_version AND (:synthetic OR NOT draft)
                """),
                params,
            ).scalar_one_or_none()
            latest = conn.execute(
                text("""
                SELECT r.version, r.accepted FROM consent_record r
                JOIN consent_version v USING (purpose, version)
                WHERE r.account_id = :account AND r.purpose = :purpose
                  AND (:synthetic OR NOT v.draft)
                ORDER BY r.position DESC LIMIT 1
                """),
                params,
            ).one_or_none()
            if accepted:
                if current != version:
                    raise VersionNoVigente
            elif latest is not None and version in (current, latest.version):
                # Una retirada referencia la evidencia previa, incluso si se publicó otra versión.
                if latest.accepted:
                    version = latest.version
                else:
                    return
            elif current != version:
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
                {**params, "version": version, "id": record_id, "accepted": accepted, "channel": channel},
            ).scalar_one_or_none()
            if inserted is not None:
                action = Accion.CONSENT_ACCEPT if accepted else Accion.CONSENT_WITHDRAW
                insertar(conn, Evento(action, Objeto.CONSENT, session.account_id, self.correlation(), record_id))
