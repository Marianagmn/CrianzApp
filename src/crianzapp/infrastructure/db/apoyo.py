"""Persistencia RF-13 con sesión, consentimiento y alcance comprobados en la transacción."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.application.apoyo import Gestion, Preferencias
from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.checkins import Participacion, participacion_vigente, sesion_activa
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones


@dataclass(frozen=True)
class Solicitud:
    id: UUID
    categoria: str
    horario: str
    canal: str
    creada: datetime
    asignada: datetime | None
    cerrada: datetime | None
    cancelada: datetime | None

    @property
    def estado(self) -> str:
        if self.cancelada is not None:
            return "cancelada"
        if self.cerrada is not None:
            return "cerrada"
        return "asignada" if self.asignada is not None else "recibida"


@dataclass(frozen=True)
class SolicitudEquipo:
    solicitud: Solicitud
    participante: UUID
    propia: bool


class ApoyoPostgres:
    def __init__(self, motor: Engine) -> None:
        self.motor = motor

    @staticmethod
    def _cuidador(conn: Connection, sesion: SesionAutorizada) -> tuple[int, Participacion | None]:
        if not sesion_activa(conn, sesion):
            return 401, None
        persona = participacion_vigente(conn, sesion.account_id, synthetic=True)
        if persona is None or not any(
            e.purpose is Finalidad.CONTACT and e.accepted for e in elecciones(conn, sesion.account_id, True)
        ):
            return 403, None
        return 200, persona

    def propias(self, sesion: SesionAutorizada) -> tuple[int, tuple[Solicitud, ...]]:
        with self.motor.begin() as conn:
            estado, persona = self._cuidador(conn, sesion)
            if persona is None:
                return estado, ()
            filas = conn.execute(
                text("""
                    SELECT id, category, time_preference, channel, created_at, assigned_at, closed_at, cancelled_at
                    FROM support_request WHERE participant_id = :participante
                    AND study_id = :estudio AND cohort_id = :cohorte
                    ORDER BY created_at DESC, id LIMIT 30
                """),
                persona.parametros(),
            )
            return 200, tuple(Solicitud(*f) for f in filas)

    def crear(
        self, sesion: SesionAutorizada, preferencias: Preferencias, clave: UUID, correlacion: UUID
    ) -> tuple[int, Solicitud | None]:
        with self.motor.begin() as conn:
            estado, persona = self._cuidador(conn, sesion)
            if persona is None:
                return estado, None
            datos = persona.parametros() | {
                "clave": clave,
                "categoria": preferencias.categoria,
                "horario": preferencias.horario,
                "canal": preferencias.canal,
            }
            anterior = conn.execute(
                text("""
                    SELECT id, category, time_preference, channel, created_at, assigned_at,
                           closed_at, cancelled_at, cohort_id
                    FROM support_request WHERE participant_id = :participante AND request_key = :clave
                """),
                datos,
            ).one_or_none()
            if anterior is not None:
                coincide = (
                    anterior.cohort_id == persona.cohorte
                    and anterior.category == preferencias.categoria
                    and anterior.time_preference == preferencias.horario
                    and anterior.channel == preferencias.canal
                )
                return (200, Solicitud(*anterior[:-1])) if coincide else (409, None)
            limites = conn.execute(
                text("""
                    SELECT count(*) FILTER (WHERE closed_at IS NULL AND cancelled_at IS NULL) AS abiertas,
                           count(*) FILTER (WHERE created_at >= :ahora - interval '24 hours') AS recientes
                    FROM support_request WHERE participant_id = :participante
                      AND (created_at >= :ahora - interval '24 hours'
                           OR (closed_at IS NULL AND cancelled_at IS NULL))
                """),
                datos,
            ).one()
            if limites.abiertas:
                return 409, None
            if limites.recientes >= 3:
                return 429, None
            asignada = conn.execute(
                text("""
                    SELECT account_id FROM role_grant
                    WHERE participant_id = :participante AND cohort_id = :cohorte AND role = 'facilitator'
                      AND revoked_at IS NULL AND support_facilitator_permitted(account_id, :participante, :cohorte)
                    ORDER BY starts_at, id LIMIT 1
                """),
                datos,
            ).scalar_one_or_none()
            fila = conn.execute(
                text("""
                    INSERT INTO support_request
                        (participant_id, study_id, cohort_id, request_key, category, time_preference, channel,
                         created_at, assigned_to, assigned_at)
                    VALUES (:participante, :estudio, :cohorte, :clave, :categoria, :horario, :canal,
                            :ahora, :facilitador,
                            CASE WHEN CAST(:facilitador AS uuid) IS NULL THEN NULL ELSE :ahora END)
                    RETURNING id, category, time_preference, channel, created_at, assigned_at, closed_at, cancelled_at
                """),
                datos | {"facilitador": asignada},
            ).one()
            insertar(
                conn, Evento(Accion.SUPPORT_CREATE, Objeto.SUPPORT_REQUEST, sesion.account_id, correlacion, fila.id)
            )
            if asignada is not None:
                insertar(
                    conn, Evento(Accion.SUPPORT_ASSIGN, Objeto.SUPPORT_REQUEST, None, correlacion, fila.id, "system")
                )
            return 201, Solicitud(*fila)

    def equipo(self, sesion: SesionAutorizada, correlacion: UUID) -> tuple[int, tuple[SolicitudEquipo, ...]]:
        with self.motor.begin() as conn:
            if not sesion_activa(conn, sesion):
                return 401, ()
            bloquear_catalogo(conn)
            actor = {"actor": sesion.account_id}
            if not conn.execute(
                text("""
                    SELECT EXISTS (
                      SELECT 1 FROM role_grant g JOIN study_participant p ON p.id = g.participant_id
                      WHERE g.account_id = :actor AND g.role = 'facilitator' AND p.active
                      AND g.study_id = p.study_id AND g.cohort_id = p.cohort_id AND g.revoked_at IS NULL
                      AND g.starts_at <= statement_timestamp()
                      AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
                    )
                """),
                actor,
            ).scalar_one():
                insertar(
                    conn,
                    Evento(
                        Accion.SUPPORT_READ,
                        Objeto.SUPPORT_REQUEST,
                        sesion.account_id,
                        correlacion,
                        reason=Motivo.OUT_OF_SCOPE,
                    ),
                )
                return 404, ()
            filas = conn.execute(
                text("""
                    SELECT id, category, time_preference, channel, created_at, assigned_at, closed_at, cancelled_at,
                           participant_id, coalesce(assigned_to = :actor, false)
                    FROM support_request r
                    WHERE cancelled_at IS NULL AND support_facilitator_permitted(:actor, participant_id, cohort_id)
                      AND (assigned_to = :actor OR (
                        closed_at IS NULL AND NOT support_facilitator_permitted(assigned_to, participant_id, cohort_id)
                      ))
                    ORDER BY (closed_at IS NOT NULL), created_at, id LIMIT 50
                """),
                actor,
            )
            insertar(
                conn,
                Evento(
                    Accion.SUPPORT_READ,
                    Objeto.SUPPORT_REQUEST,
                    sesion.account_id,
                    correlacion,
                    effective_role="facilitator",
                ),
            )
            return 200, tuple(SolicitudEquipo(Solicitud(*f[:8]), f[8], f[9]) for f in filas)

    def gestionar(self, sesion: SesionAutorizada, ticket: UUID, accion: Gestion, correlacion: UUID) -> int:
        with self.motor.begin() as conn:
            actor = sesion.account_id
            if not sesion_activa(conn, sesion):
                return 401
            bloquear_catalogo(conn)
            datos = {"actor": actor, "ticket": ticket}
            fila = conn.execute(
                text("""
                    SELECT assigned_to, closed_at FROM support_request
                    WHERE id = :ticket AND cancelled_at IS NULL
                      AND support_facilitator_permitted(:actor, participant_id, cohort_id)
                      AND (assigned_to = :actor OR (
                        closed_at IS NULL AND NOT support_facilitator_permitted(assigned_to, participant_id, cohort_id)
                      ))
                    FOR UPDATE
                """),
                datos,
            ).one_or_none()
            evento = Accion.SUPPORT_ASSIGN if accion is Gestion.ASIGNAR else Accion.SUPPORT_CLOSE
            if fila is None:
                insertar(conn, Evento(evento, Objeto.SUPPORT_REQUEST, actor, correlacion, reason=Motivo.OUT_OF_SCOPE))
                return 404
            if accion is Gestion.ASIGNAR:
                if fila.assigned_to == actor:
                    return 204
                cambio = text("""
                    UPDATE support_request SET assigned_to = :actor, assigned_at = clock_timestamp()
                    WHERE id = :ticket
                """)
            else:
                if fila.assigned_to != actor:
                    return 409
                if fila.closed_at is not None:
                    return 204
                cambio = text("UPDATE support_request SET closed_at = clock_timestamp() WHERE id = :ticket")
            conn.execute(cambio, datos)
            insertar(conn, Evento(evento, Objeto.SUPPORT_REQUEST, actor, correlacion, ticket, "facilitator"))
            return 204
