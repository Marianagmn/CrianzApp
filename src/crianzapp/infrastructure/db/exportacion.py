"""Permisos caducables y exportación seudonimizada RF-16."""

import hmac
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.checkins import sesion_activa
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo


@dataclass(frozen=True)
class PermisoExportacion:
    id: UUID
    vence: datetime


def _investigadora(conn: Connection, cuenta: UUID, estudio: UUID) -> bool:
    return (
        conn.execute(
            text("""
            SELECT id FROM role_grant
            WHERE account_id = :a AND study_id = :s AND role = 'researcher'
              AND cohort_id IS NULL AND participant_id IS NULL AND revoked_at IS NULL
              AND starts_at <= statement_timestamp()
              AND (ends_at IS NULL OR ends_at > statement_timestamp())
            LIMIT 1
        """),
            {"a": cuenta, "s": estudio},
        ).scalar_one_or_none()
        is not None
    )


class ExportacionesPostgres:
    def __init__(self, motor: Engine, synthetic: bool, clave: str) -> None:
        self.motor = motor
        self.synthetic = synthetic
        self.clave = clave.encode()

    def crear(
        self, sesion: SesionAutorizada, estudio: UUID, correlacion: UUID
    ) -> tuple[int, PermisoExportacion | None]:
        with self.motor.begin() as conn:
            actor = sesion.account_id
            if not sesion_activa(conn, sesion):
                return 401, None
            if not _investigadora(conn, actor, estudio):
                _auditar(conn, Accion.RESEARCH_EXPORT_CREATE, actor, correlacion, None, Motivo.OUT_OF_SCOPE)
                return 404, None
            autenticacion_reciente = conn.execute(
                text("""
                    SELECT digest FROM identity_session
                    WHERE digest = :digest AND created_at >= clock_timestamp() - interval '15 minutes'
                """),
                {"digest": sesion.digest},
            ).scalar_one_or_none()
            if autenticacion_reciente is None:
                return 403, None
            fila = conn.execute(
                text("""
                    INSERT INTO research_export (researcher_id, study_id, expires_at)
                    VALUES (:a, :s, clock_timestamp() + interval '15 minutes')
                    RETURNING id, expires_at
                """),
                {"a": actor, "s": estudio},
            ).one()
            _auditar(conn, Accion.RESEARCH_EXPORT_CREATE, actor, correlacion, fila.id)
            return 201, PermisoExportacion(fila.id, fila.expires_at)

    def revocar(self, sesion: SesionAutorizada, permiso: UUID, correlacion: UUID) -> int:
        with self.motor.begin() as conn:
            actor = sesion.account_id
            if not sesion_activa(conn, sesion):
                return 401
            fila = conn.execute(
                text("""
                    SELECT revoked_at FROM research_export WHERE id = :id AND researcher_id = :a FOR UPDATE
                """),
                {"id": permiso, "a": actor},
            ).one_or_none()
            if fila is None:
                _auditar(conn, Accion.RESEARCH_EXPORT_REVOKE, actor, correlacion, None, Motivo.OUT_OF_SCOPE)
                return 404
            if fila.revoked_at is None:
                conn.execute(
                    text("UPDATE research_export SET revoked_at = clock_timestamp() WHERE id = :id"), {"id": permiso}
                )
                _auditar(conn, Accion.RESEARCH_EXPORT_REVOKE, actor, correlacion, permiso)
            return 204

    def descargar(
        self, sesion: SesionAutorizada, permiso: UUID, correlacion: UUID
    ) -> tuple[int, list[tuple[object, ...]]]:
        with self.motor.begin() as conn:
            actor = sesion.account_id
            if not sesion_activa(conn, sesion):
                return 401, []
            bloquear_catalogo(conn)
            datos = conn.execute(
                text("""
                    SELECT study_id FROM research_export
                    WHERE id = :id AND researcher_id = :a AND revoked_at IS NULL AND expires_at > clock_timestamp()
                    FOR UPDATE
                """),
                {"id": permiso, "a": actor},
            ).one_or_none()
            if datos is None or not _investigadora(conn, actor, datos.study_id):
                _auditar(conn, Accion.RESEARCH_EXPORT_DOWNLOAD, actor, correlacion, None, Motivo.OUT_OF_SCOPE)
                return 404, []
            filas = conn.execute(
                text("""
                    SELECT r.participant_id, c.code AS cohorte, s.code, v.version, s.phase, r.total,
                           r.subscales::text AS subscales, r.answers::text AS answers
                    FROM instrument_response r
                    JOIN instrument_schedule s ON s.id = r.schedule_id
                    JOIN instrument_version v ON v.id = s.instrument_version_id
                    JOIN program_cohort c ON c.id = s.cohort_id
                    WHERE s.study_id = :estudio AND EXISTS (
                        SELECT 1 FROM dashboard_members(:actor, c.id, :sintetico) m
                        WHERE m.participant_id = r.participant_id AND r.submitted_at >= m.started_at
                          AND (m.ended_at IS NULL OR r.submitted_at < m.ended_at)
                    )
                    ORDER BY c.code, r.participant_id, s.opens_at, s.code
                """),
                {"actor": actor, "estudio": datos.study_id, "sintetico": self.synthetic},
            )
            salida = [(self._seudonimo(datos.study_id, fila.participant_id), *fila[1:]) for fila in filas]
            _auditar(conn, Accion.RESEARCH_EXPORT_DOWNLOAD, actor, correlacion, permiso)
            return 200, salida

    def _seudonimo(self, estudio: UUID, participante: UUID) -> str:
        return hmac.digest(self.clave, f"rf16|{estudio}|{participante}".encode(), "sha256").hex()[:32]


def _auditar(
    conn: Connection,
    accion: Accion,
    actor: UUID,
    correlacion: UUID,
    permiso: UUID | None,
    motivo: Motivo | None = None,
) -> None:
    insertar(conn, Evento(accion, Objeto.RESEARCH_EXPORT, actor, correlacion, permiso, "researcher", motivo))
