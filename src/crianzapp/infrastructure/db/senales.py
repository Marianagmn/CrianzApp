"""Cola persistente de señales, con auditoría y alcance individual (S9)."""

import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto
from crianzapp.application.escalamiento import CATEGORIAS_RIESGO, SenalNoDisponible, Transicion
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones
from crianzapp.infrastructure.db.identidad import sesion_vigente

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SafetySignal:
    id: UUID
    participante: UUID
    categoria: str
    origen: str
    creada: datetime
    asignada: datetime | None
    atendida: datetime | None
    propia: bool
    libre: bool

    @property
    def segundos_atencion(self) -> int | None:
        return None if self.atendida is None else int((self.atendida - self.creada).total_seconds())


class SenalesPostgres:
    def __init__(self, motor: Engine, synthetic: bool) -> None:
        self.motor = motor
        self.synthetic = synthetic

    def emitir(self, account: UUID, categoria: str, origen: str) -> bool:
        try:
            with self.motor.begin() as conn:
                return self.emitir_en(conn, account, categoria, origen)
        except SQLAlchemyError as error:
            # El registro no lleva ni la pregunta ni errores detallados del driver.
            LOGGER.error("signal_write_failed error=%s", type(error).__name__)
            raise SenalNoDisponible from None

    def emitir_en(self, conn: Connection, account: UUID, categoria: str, origen: str) -> bool:
        if origen not in {"chat", "simulador"} or categoria not in CATEGORIAS_RIESGO:
            raise ValueError("Categoría u origen fuera del protocolo")
        if not _cuenta(conn, account):
            return False
        bloquear_catalogo(conn)
        if not any(
            e.purpose is Finalidad.SERVICE and e.accepted and (self.synthetic or not e.draft)
            for e in elecciones(conn, account, self.synthetic)
        ):
            return False
        fila = conn.execute(
            text("""
                SELECT id, study_id, cohort_id FROM study_participant
                WHERE id = study_own_participant(:cuenta) AND active
            """),
            {"cuenta": account},
        ).one_or_none()
        if fila is None:
            return False
        self._crear(conn, fila.id, fila.study_id, fila.cohort_id, categoria, origen, account)
        return True

    def evaluar_estres(self, conn: Connection, participante: UUID, estudio: UUID, cohorte: UUID) -> None:
        niveles = (
            conn.execute(
                text("""
                SELECT r.value FROM checkin_response r JOIN checkin_offer o ON o.id = r.offer_id
                WHERE o.participant_id = :p AND o.cohort_id = :c AND r.kind = 'estres' AND r.value IS NOT NULL
                ORDER BY r.responded_at DESC, r.offer_id DESC LIMIT 2
            """),
                {"p": participante, "c": cohorte},
            )
            .scalars()
            .all()
        )
        if niveles and (niveles[0] == 5 or (len(niveles) == 2 and min(niveles) >= 4)):
            self._crear(conn, participante, estudio, cohorte, "estres", "checkin", None)

    @staticmethod
    def _crear(
        conn: Connection,
        participante: UUID,
        estudio: UUID,
        cohorte: UUID,
        categoria: str,
        origen: str,
        cuenta: UUID | None,
    ) -> None:
        registro = conn.execute(
            text("""
                INSERT INTO safety_signal (participant_id, study_id, cohort_id, category, source)
                VALUES (:p, :e, :c, :categoria, :origen)
                ON CONFLICT DO NOTHING RETURNING id
            """),
            {"p": participante, "e": estudio, "c": cohorte, "categoria": categoria, "origen": origen},
        ).scalar_one_or_none()
        if registro is not None:
            insertar(conn, Evento(Accion.SAFETY_EMIT, Objeto.SAFETY_SIGNAL, cuenta, uuid4(), registro))

    def cola(self, sesion: SesionAutorizada, correlacion: UUID) -> tuple[int, tuple[SafetySignal, ...]]:
        with self.motor.begin() as conn:
            if not _cuenta(conn, sesion.account_id) or not sesion_vigente(conn, sesion):
                return 401, ()
            bloquear_catalogo(conn)
            actor = {"actor": sesion.account_id, "sintetico": self.synthetic}
            asignado = conn.execute(
                text("""
                    SELECT 1 FROM role_grant g JOIN study_participant p ON p.id = g.participant_id
                    WHERE g.account_id = :actor AND g.role = 'facilitator' AND p.active
                      AND g.cohort_id = p.cohort_id AND g.study_id = p.study_id
                      AND g.revoked_at IS NULL AND g.starts_at <= statement_timestamp()
                      AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
                    LIMIT 1
                """),
                actor,
            ).scalar_one_or_none()
            if asignado is None:
                insertar(
                    conn,
                    Evento(
                        Accion.SAFETY_READ,
                        Objeto.SAFETY_SIGNAL,
                        sesion.account_id,
                        correlacion,
                        reason=Motivo.OUT_OF_SCOPE,
                    ),
                )
                return 404, ()
            filas = conn.execute(
                text("""
                    SELECT s.id, s.participant_id, s.category, s.source, s.created_at, s.assigned_at, s.acknowledged_at,
                           coalesce(s.assigned_to = :actor, false) AS propia, libre.valor
                    FROM safety_signal s JOIN study_participant p ON p.id = s.participant_id
                    CROSS JOIN LATERAL (
                        SELECT NOT EXISTS (
                            SELECT 1 FROM identity_account a
                            WHERE a.id = s.assigned_to AND a.active AND a.verified_at IS NOT NULL
                              AND study_facilitator_consent(a.id, s.participant_id, :sintetico)
                        ) AS valor
                    ) libre
                    WHERE s.cohort_id = p.cohort_id AND p.active
                      AND study_facilitator_consent(:actor, s.participant_id, :sintetico)
                      AND s.closed_at IS NULL AND (s.assigned_to = :actor OR libre.valor)
                    ORDER BY s.created_at, s.id LIMIT 100
                """),
                actor,
            )
            insertar(
                conn,
                Evento(
                    Accion.SAFETY_READ,
                    Objeto.SAFETY_SIGNAL,
                    sesion.account_id,
                    correlacion,
                    effective_role="facilitator",
                ),
            )
            return 200, tuple(SafetySignal(*fila) for fila in filas)

    def transicionar(self, sesion: SesionAutorizada, senal: UUID, transicion: Transicion, correlacion: UUID) -> int:
        with self.motor.begin() as conn:
            actor = sesion.account_id
            if not _cuenta(conn, actor) or not sesion_vigente(conn, sesion):
                return 401
            bloquear_catalogo(conn)
            params = {"actor": actor, "sintetico": self.synthetic, "senal": senal}
            fila = conn.execute(
                text("""
                    SELECT s.assigned_to, s.acknowledged_at, s.closed_at, NOT EXISTS (
                        SELECT 1 FROM identity_account a
                        WHERE a.id = s.assigned_to AND a.active AND a.verified_at IS NOT NULL
                          AND study_facilitator_consent(a.id, s.participant_id, :sintetico)
                    ) AS libre
                    FROM safety_signal s JOIN study_participant p ON p.id = s.participant_id
                    WHERE s.id = :senal AND s.cohort_id = p.cohort_id AND p.active
                      AND study_facilitator_consent(:actor, s.participant_id, :sintetico) FOR UPDATE OF s
                """),
                params,
            ).one_or_none()
            if fila is None or (fila.assigned_to != actor and (not fila.libre or fila.closed_at is not None)):
                insertar(
                    conn,
                    Evento(
                        Accion.SAFETY_TRANSITION, Objeto.SAFETY_SIGNAL, actor, correlacion, reason=Motivo.OUT_OF_SCOPE
                    ),
                )
                return 404

            if transicion is Transicion.ASIGNAR:
                if fila.assigned_to == actor:
                    return 204
                cambio = """
                    UPDATE safety_signal SET assigned_to = :actor, assigned_at = clock_timestamp(),
                                             acknowledged_at = NULL
                    WHERE id = :senal
                """
            elif transicion is Transicion.ATENDER:
                if fila.assigned_to != actor or fila.closed_at is not None:
                    return 409
                if fila.acknowledged_at is not None:
                    return 204
                cambio = "UPDATE safety_signal SET acknowledged_at = clock_timestamp() WHERE id = :senal"
            else:
                if fila.assigned_to != actor or fila.acknowledged_at is None:
                    return 409
                if fila.closed_at is not None:
                    return 204
                cambio = "UPDATE safety_signal SET closed_at = clock_timestamp() WHERE id = :senal"
            conn.execute(text(cambio), params)
            acciones = {
                Transicion.ASIGNAR: Accion.SAFETY_ASSIGN,
                Transicion.ATENDER: Accion.SAFETY_ACKNOWLEDGE,
                Transicion.CERRAR: Accion.SAFETY_CLOSE,
            }
            insertar(conn, Evento(acciones[transicion], Objeto.SAFETY_SIGNAL, actor, correlacion, senal, "facilitator"))
            return 204


def _cuenta(conn: Connection, account: UUID) -> bool:
    return (
        conn.execute(
            text("""
            SELECT id FROM identity_account WHERE id = :a AND active AND verified_at IS NOT NULL FOR UPDATE
        """),
            {"a": account},
        ).scalar_one_or_none()
        is not None
    )
