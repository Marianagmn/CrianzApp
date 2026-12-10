"""Fuente del tablero S8, auditada y acotada por los grants del actor."""

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto
from crianzapp.application.dashboard import metricas as m
from crianzapp.application.dashboard.privacidad import informe
from crianzapp.calendario import dia_local, inicio_dia
from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo
from crianzapp.infrastructure.db.identidad import sesion_vigente


@dataclass(frozen=True)
class VistaTablero:
    cohortes: list[str]
    codigo: str
    corte: date
    asignados: list[str]
    informe: dict[str, Any] | None
    calor: m.Calor | None = None
    asistencia: bool = False
    sesiones: tuple[tuple[UUID, date], ...] = ()
    integrantes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Miembro:
    id: UUID
    inicia: datetime
    termina: datetime | None
    consentimiento: datetime

    def solapa(self, inicio: datetime, fin: datetime) -> bool:
        return self.inicia < fin and (self.termina is None or self.termina > inicio)


def _vigente(conn: Connection, sesion: SesionAutorizada) -> bool:
    cuenta = conn.execute(
        text("SELECT id FROM identity_account WHERE id = :id AND active AND verified_at IS NOT NULL FOR UPDATE"),
        {"id": sesion.account_id},
    ).scalar_one_or_none()
    return cuenta is not None and sesion_vigente(conn, sesion)


class TableroPostgres:
    def __init__(self, motor: Engine, synthetic: bool, zona: tzinfo | None = None) -> None:
        self.motor = motor
        self.synthetic = synthetic
        self.zona = zona or resolver_zona(ZONA_POR_DEFECTO)

    def _medianoche(self, dia: date) -> datetime:
        return inicio_dia(dia, self.zona)

    def _hoy(self, conn: Connection) -> date:
        ahora: datetime = conn.execute(text("SELECT clock_timestamp()")).scalar_one()
        return dia_local(ahora, self.zona)

    def _miembros(self, conn: Connection, cuenta: UUID, cohorte: UUID) -> list[Miembro]:
        return [
            Miembro(*fila)
            for fila in conn.execute(
                text("""
                    SELECT participant_id, started_at, ended_at, consent_stamp
                    FROM dashboard_members(:actor, :cohorte, :sintetico)
                    ORDER BY participant_id, started_at
                """),
                {"actor": cuenta, "cohorte": cohorte, "sintetico": self.synthetic},
            )
        ]

    def vista(
        self,
        sesion: SesionAutorizada,
        codigo: str | None,
        participante: UUID | None,
        correlacion: UUID,
        exportar: bool = False,
    ) -> tuple[int, VistaTablero | None]:
        with self.motor.begin() as conn:
            conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
            if not _vigente(conn, sesion):
                return 401, None
            bloquear_catalogo(conn)
            parametros = {"actor": sesion.account_id, "sintetico": self.synthetic}
            cohortes = conn.execute(
                text("""
                    SELECT c.id, c.code, c.starts_on, c.weeks, rol.role,
                           ARRAY(
                               SELECT DISTINCT g.participant_id FROM role_grant g
                               JOIN study_participant p ON p.id = g.participant_id AND p.active AND p.cohort_id = c.id
                               WHERE g.account_id = :actor AND g.role = 'facilitator'
                                 AND g.cohort_id = c.id AND g.study_id = c.study_id
                                 AND g.revoked_at IS NULL AND g.starts_at <= statement_timestamp()
                                 AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
                                 AND study_facilitator_consent(:actor, p.id, :sintetico)
                               ORDER BY g.participant_id
                           ) AS asignados
                    FROM program_cohort c
                    CROSS JOIN LATERAL (SELECT dashboard_aggregate_role(:actor, c.id) AS role) rol
                    ORDER BY c.code
                """),
                parametros,
            ).all()
            permitidas = {c.code: c for c in cohortes if c.role is not None or c.asignados}
            elegida = permitidas.get(codigo) if codigo else next(iter(permitidas.values()), None)
            accion = Accion.DASHBOARD_EXPORT if exportar else Accion.DASHBOARD_READ
            if elegida is None or (exportar and elegida.role is None):
                self._denegar(conn, sesion.account_id, accion, correlacion)
                return 404, None

            hoy = self._hoy(conn)
            corte = elegida.starts_on + timedelta(days=elegida.weeks * 7 - 1)
            asignados = [str(p) for p in elegida.asignados]
            if participante is None and elegida.role is None:
                participante = elegida.asignados[0]

            if participante is not None:
                if participante not in elegida.asignados or exportar:
                    self._denegar(conn, sesion.account_id, accion, correlacion)
                    return 404, None
                insertar(
                    conn,
                    Evento(
                        Accion.DASHBOARD_INDIVIDUAL,
                        Objeto.PARTICIPANT,
                        sesion.account_id,
                        correlacion,
                        participante,
                        "facilitator",
                    ),
                )
                desde = self._medianoche(hoy - timedelta(days=27))
                eventos = self._eventos(conn, elegida.id, [participante], desde, self._medianoche(hoy + timedelta(1)))
                datos = m.DatosCohorte(elegida.code, elegida.starts_on, elegida.weeks, (str(participante),), eventos)
                return 200, VistaTablero(
                    list(permitidas), elegida.code, hoy, asignados, None, m.mapa_de_calor(datos, hoy)
                )

            insertar(conn, Evento(accion, Objeto.COHORT, sesion.account_id, correlacion, elegida.id, elegida.role))
            cierre = self._medianoche(corte + timedelta(days=1))
            inicio = self._medianoche(elegida.starts_on)
            miembros = [m for m in self._miembros(conn, sesion.account_id, elegida.id) if m.solapa(inicio, cierre)]
            estadisticas = None
            if hoy > corte + timedelta(days=1):
                estadisticas = self._liberacion(conn, sesion.account_id, elegida, corte, miembros)
            sesiones: tuple[tuple[UUID, date], ...] = ()
            integrantes: tuple[str, ...] = ()
            puede_marcar = elegida.role == "facilitator" and hoy <= corte + timedelta(days=1)
            if puede_marcar and not exportar:
                lista = conn.execute(
                    text("""
                        SELECT id, scheduled_on FROM program_session
                        WHERE cohort_id = :cohorte AND published AND scheduled_on <= :hoy
                        ORDER BY scheduled_on
                    """),
                    {"cohorte": elegida.id, "hoy": hoy},
                )
                sesiones = tuple((s.id, s.scheduled_on) for s in lista)
                integrantes = tuple(sorted({str(miembro.id) for miembro in miembros}))
            return 200, VistaTablero(
                list(permitidas),
                elegida.code,
                corte,
                asignados,
                estadisticas,
                asistencia=puede_marcar,
                sesiones=sesiones,
                integrantes=integrantes,
            )

    def _liberacion(
        self, conn: Connection, cuenta: UUID, cohorte: Any, corte: date, miembros: list[Miembro]
    ) -> dict[str, Any] | None:
        # Un solo corte por cohorte. El candado serializa su creación entre workers.
        conn.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:cohorte AS text), 8))"), {"cohorte": cohorte.id}
        )
        huella = sha256(
            "|".join(
                f"{m.id}/{m.inicia.isoformat()}/{m.termina}/{m.consentimiento.isoformat()}" for m in miembros
            ).encode()
        ).digest()
        anterior = conn.execute(
            text("SELECT cutoff, membership_fingerprint, report FROM dashboard_release WHERE cohort_id = :cohorte"),
            {"cohorte": cohorte.id},
        ).one_or_none()
        if anterior is not None:
            return (
                dict(anterior.report)
                if anterior.cutoff == corte and anterior.membership_fingerprint == huella
                else None
            )

        conjunto = sorted({m.id for m in miembros})
        desde = self._medianoche(cohorte.starts_on)
        hasta = self._medianoche(corte + timedelta(1))
        eventos = self._eventos(conn, cohorte.id, conjunto, desde, hasta)
        extra = self._datos_agregados(conn, cuenta, cohorte.id, conjunto, desde, hasta)
        datos = m.DatosCohorte(
            cohorte.code, cohorte.starts_on, cohorte.weeks, tuple(map(str, conjunto)), eventos, **extra
        )
        semanas = []
        for i in range(cohorte.weeks):
            inicio = self._medianoche(cohorte.starts_on + timedelta(days=i * 7))
            fin = self._medianoche(cohorte.starts_on + timedelta(days=(i + 1) * 7))
            semanas.append({str(m.id) for m in miembros if m.solapa(inicio, fin)})
        resultado = informe(datos, semanas)
        conn.execute(
            text("""
                INSERT INTO dashboard_release (cohort_id, cutoff, membership_fingerprint, report)
                VALUES (:cohorte, :corte, :huella, CAST(:informe AS jsonb))
            """),
            {"cohorte": cohorte.id, "corte": corte, "huella": huella, "informe": json.dumps(resultado)},
        )
        return resultado

    def _eventos(
        self, conn: Connection, cohorte: UUID, personas: list[UUID], desde: datetime, hasta: datetime
    ) -> tuple[m.Evento, ...]:
        filas = conn.execute(
            text("""
                SELECT participant_id, kind, occurred_at, NULL::integer AS valor
                FROM study_activity WHERE cohort_id = :cohorte AND participant_id = ANY(:personas)
                  AND occurred_at >= :desde AND occurred_at < :hasta
                UNION ALL
                SELECT o.participant_id, 'checkin_enviado', o.offered_at, NULL::integer
                FROM checkin_offer o WHERE o.cohort_id = :cohorte AND o.participant_id = ANY(:personas)
                  AND o.offered_at >= :desde AND o.offered_at < :hasta
                UNION ALL
                SELECT o.participant_id, 'checkin_respondido', o.offered_at,
                       CASE WHEN r.kind = 'estres' THEN r.value END
                FROM checkin_offer o JOIN checkin_response r ON r.offer_id = o.id
                WHERE o.cohort_id = :cohorte AND o.participant_id = ANY(:personas)
                  AND o.offered_at >= :desde AND o.offered_at < :hasta
                  AND r.responded_at < :hasta AND r.value IS NOT NULL
            """),
            {"cohorte": cohorte, "personas": personas, "desde": desde, "hasta": hasta},
        )
        return tuple(m.Evento(str(f[0]), f[1], f[2].astimezone(self.zona), f[3]) for f in filas)

    def _datos_agregados(
        self, conn: Connection, cuenta: UUID, cohorte: UUID, personas: list[UUID], desde: datetime, hasta: datetime
    ) -> dict[str, Any]:
        params = {
            "cohorte": cohorte,
            "personas": personas,
            "desde": desde,
            "hasta": hasta,
            "actor": cuenta,
            "sintetico": self.synthetic,
        }
        turnos = conn.execute(
            text("""
                SELECT * FROM dashboard_turns(:actor, :cohorte, :sintetico)
                WHERE occurred_at >= :desde AND occurred_at < :hasta
            """),
            params,
        )
        asistencias = conn.execute(
            text("""
                SELECT a.participant_id FROM study_attendance a JOIN program_session s ON s.id = a.session_id
                WHERE s.cohort_id = :cohorte AND s.published AND a.participant_id = ANY(:personas)
                  AND s.scheduled_on >= CAST(:desde AS date) AND s.scheduled_on < CAST(:hasta AS date) AND a.attended
            """),
            params,
        ).scalars()
        sesiones = conn.execute(
            text("""
                SELECT count(*) FROM program_session
                WHERE cohort_id = :cohorte AND published AND scheduled_on >= CAST(:desde AS date)
                    AND scheduled_on < CAST(:hasta AS date)
            """),
            params,
        ).scalar_one()
        publicados = conn.execute(text("SELECT count(*) FROM content_version WHERE status = 'publicada'")).scalar_one()
        sentimientos = conn.execute(
            text("""
                SELECT DISTINCT ON (o.participant_id) r.sentiment
                FROM checkin_offer o JOIN checkin_response r ON r.offer_id = o.id
                WHERE o.cohort_id = :cohorte AND o.participant_id = ANY(:personas)
                    AND o.offered_at >= :desde AND r.responded_at < :hasta AND r.sentiment IS NOT NULL
                ORDER BY o.participant_id, r.responded_at DESC, r.offer_id
            """),
            params,
        ).scalars()
        return {
            "turnos": tuple(m.TurnoIA(str(f[0]), f[1].astimezone(self.zona), *f[2:]) for f in turnos),
            "asistencias": Counter(map(str, asistencias)),
            "sesiones_programadas": sesiones,
            "modulos_en_ruta": publicados,
            "sentimientos": tuple(sentimientos),
        }

    def marcar(
        self, sesion: SesionAutorizada, encuentro: UUID, participante: UUID, asistio: bool, correlacion: UUID
    ) -> int:
        with self.motor.begin() as conn:
            if not _vigente(conn, sesion):
                return 401
            bloquear_catalogo(conn)
            registro = conn.execute(
                text("""
                    SELECT s.cohort_id, s.scheduled_on, c.starts_on, c.weeks
                    FROM program_session s JOIN program_cohort c ON c.id = s.cohort_id
                    WHERE s.id = :id AND s.published
                      AND dashboard_aggregate_role(:actor, s.cohort_id) = 'facilitator'
                """),
                {"id": encuentro, "actor": sesion.account_id},
            ).one_or_none()
            if registro is None:
                self._denegar(conn, sesion.account_id, Accion.ATTENDANCE_MARK, correlacion)
                return 404
            hoy = self._hoy(conn)
            desde = self._medianoche(registro.scheduled_on)
            fin = registro.starts_on + timedelta(days=registro.weeks * 7)
            if (
                hoy < registro.scheduled_on
                or hoy > fin
                or not any(
                    m.id == participante and m.solapa(desde, self._medianoche(registro.scheduled_on + timedelta(1)))
                    for m in self._miembros(conn, sesion.account_id, registro.cohort_id)
                )
            ):
                self._denegar(conn, sesion.account_id, Accion.ATTENDANCE_MARK, correlacion)
                return 404
            conn.execute(
                text("""
                    SELECT pg_advisory_xact_lock(hashtextextended(CAST(:cohorte AS text), 8))
                """),
                {"cohorte": registro.cohort_id},
            )
            if (
                conn.execute(
                    text("SELECT cohort_id FROM dashboard_release WHERE cohort_id = :cohorte"),
                    {"cohorte": registro.cohort_id},
                ).scalar_one_or_none()
                is not None
            ):
                return 409
            conn.execute(
                text("""
                    INSERT INTO study_attendance (session_id, participant_id, marked_by, attended)
                    VALUES (:sesion, :participante, :actor, :asistio)
                    ON CONFLICT (session_id, participant_id) DO UPDATE SET attended = EXCLUDED.attended,
                       marked_by = EXCLUDED.marked_by, marked_at = clock_timestamp()
                    WHERE study_attendance.attended IS DISTINCT FROM EXCLUDED.attended
                """),
                {"sesion": encuentro, "participante": participante, "actor": sesion.account_id, "asistio": asistio},
            )
            insertar(
                conn,
                Evento(
                    Accion.ATTENDANCE_MARK,
                    Objeto.PARTICIPANT,
                    sesion.account_id,
                    correlacion,
                    participante,
                    "facilitator",
                ),
            )
            return 204

    @staticmethod
    def _denegar(conn: Connection, actor: UUID, accion: Accion, correlacion: UUID) -> None:
        insertar(conn, Evento(accion, Objeto.COHORT, actor, correlacion, reason=Motivo.OUT_OF_SCOPE))
