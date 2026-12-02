"""Ofertas de check-in y telemetría en PostgreSQL. Solo recibe eventos del servidor."""

import hmac
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import Connection, Engine, text

from crianzapp.application.checkins import RespuestaCheckin, TipoCheckin
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones
from crianzapp.infrastructure.db.identidad import sesion_vigente
from crianzapp.infrastructure.knowledge.sentimiento import clasificar

BOGOTA = ZoneInfo("America/Bogota")


@dataclass(frozen=True)
class Participacion:
    participante: UUID
    estudio: UUID
    cohorte: UUID
    ahora: datetime
    investiga: bool

    def parametros(self) -> dict[str, object]:
        return {
            "participante": self.participante,
            "estudio": self.estudio,
            "cohorte": self.cohorte,
            "ahora": self.ahora,
            "dia": self.ahora.astimezone(BOGOTA).date(),
        }


class ActividadPostgres:
    def __init__(
        self,
        motor: Engine,
        synthetic: bool,
        secret: str,
        evaluar_estres: Callable[[Connection, UUID, UUID, UUID], None] | None = None,
    ) -> None:
        self.motor = motor
        self.synthetic = synthetic
        self.secret = secret.encode()
        self.evaluar_estres = evaluar_estres

    def _participacion(self, conn: Connection, cuenta: UUID) -> Participacion | None:
        bloquear_catalogo(conn)
        actual = conn.execute(
            text("""
                SELECT p.id, p.study_id, p.cohort_id, clock_timestamp() AS ahora
                FROM study_participant p
                WHERE p.id = study_own_participant(:cuenta) AND p.active AND EXISTS (
                    SELECT 1 FROM role_grant g
                    WHERE g.account_id = :cuenta AND g.role = 'caregiver' AND g.participant_id = p.id
                      AND g.study_id = p.study_id AND g.cohort_id = p.cohort_id AND g.revoked_at IS NULL
                      AND g.starts_at <= statement_timestamp()
                      AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
                )
            """),
            {"cuenta": cuenta},
        ).one_or_none()
        if actual is None:
            return None
        vigentes = {
            e.purpose
            for e in elecciones(conn, cuenta, self.synthetic)
            if e.accepted and (self.synthetic or not e.draft)
        }
        if Finalidad.SERVICE not in vigentes:
            return None
        return Participacion(actual.id, actual.study_id, actual.cohort_id, actual.ahora, Finalidad.RESEARCH in vigentes)

    @staticmethod
    def _sesion(conn: Connection, session: SesionAutorizada) -> bool:
        cuenta = conn.execute(
            text("""
                SELECT id FROM identity_account WHERE id = :cuenta AND active AND verified_at IS NOT NULL FOR UPDATE
            """),
            {"cuenta": session.account_id},
        ).scalar_one_or_none()
        return cuenta is not None and sesion_vigente(conn, session)

    def inicio(self, conn: Connection, cuenta: UUID) -> None:
        persona = self._participacion(conn, cuenta)
        if persona is not None and persona.investiga:
            self._evento(conn, persona, "inicio_sesion")

    def completado(self, conn: Connection, cuenta: UUID, item: UUID, version: UUID, minutos: int) -> None:
        persona = self._participacion(conn, cuenta)
        if persona is None or not persona.investiga:
            return
        apertura: datetime | None = conn.execute(
            text("""
                SELECT max(occurred_at) FROM study_activity
                WHERE participant_id = :participante AND cohort_id = :cohorte AND item_id = :item
                  AND version_id = :version AND kind = 'modulo_abierto' AND local_day = :dia
            """),
            persona.parametros() | {"item": item, "version": version},
        ).scalar_one()
        segundos = None
        if apertura is not None:
            segundos = max(0, min(int((persona.ahora - apertura).total_seconds()), minutos * 60, 1200))
        self._evento(conn, persona, "modulo_completado", item, version, segundos)

    def ofrecer_inicio(self, session: SesionAutorizada) -> bool:
        with self.motor.begin() as conn:
            if not self._sesion(conn, session):
                return False
            persona = self._participacion(conn, session.account_id)
            if persona is None:
                return False
            dia = persona.ahora.astimezone(BOGOTA).date()
            ingreso: datetime = conn.execute(
                text("SELECT created_at FROM identity_session WHERE digest = :digest"), {"digest": session.digest}
            ).scalar_one()
            if ingreso.astimezone(BOGOTA).date() != dia:
                return False
            return self._ofrecer(conn, persona, TipoCheckin.ESTRES, None, dia, _medianoche(dia + timedelta(days=1)))

    def abrir_modulo(self, session: SesionAutorizada, item: UUID, version: UUID) -> frozenset[TipoCheckin]:
        with self.motor.begin() as conn:
            if not self._sesion(conn, session):
                return frozenset()
            persona = self._participacion(conn, session.account_id)
            if (
                persona is None
                or not conn.execute(
                    text("SELECT id FROM content_version WHERE id = :version AND status = 'publicada' FOR SHARE"),
                    {"version": version},
                ).scalar_one_or_none()
            ):
                return frozenset()
            if persona.investiga:
                self._evento(conn, persona, "modulo_abierto", item, version)
            marca: datetime | None = conn.execute(
                text("SELECT completed_at FROM content_completion WHERE account_id = :cuenta AND item_id = :item"),
                {"cuenta": session.account_id, "item": item},
            ).scalar_one_or_none()
            if marca is None:
                return frozenset()
            dia = _lunes(persona.ahora)
            ofertas = {
                TipoCheckin.MODULO: self._ofrecer(
                    conn, persona, TipoCheckin.MODULO, item, None, marca + timedelta(days=7)
                ),
                TipoCheckin.PRACTICA: self._ofrecer(
                    conn, persona, TipoCheckin.PRACTICA, item, dia, _medianoche(dia + timedelta(days=7))
                ),
            }
            return frozenset(tipo for tipo, disponible in ofertas.items() if disponible)

    @staticmethod
    def _ofrecer(
        conn: Connection,
        persona: Participacion,
        tipo: TipoCheckin,
        item: UUID | None,
        periodo: date | None,
        vence: datetime,
    ) -> bool:
        if vence <= persona.ahora:
            return False
        datos = persona.parametros() | {"item": item, "tipo": tipo, "periodo": periodo, "vence": vence}
        conn.execute(
            text("""
                INSERT INTO checkin_offer (participant_id, study_id, cohort_id, item_id, kind, period,
                                           offered_at, expires_at)
                VALUES (:participante, :estudio, :cohorte, :item, :tipo, :periodo, :ahora, :vence)
                ON CONFLICT (participant_id, kind, item_id, period) DO NOTHING
            """),
            datos,
        )
        return _oferta_pendiente(conn, datos) is not None

    def responder(self, session: SesionAutorizada, clave: UUID, respuesta: RespuestaCheckin) -> tuple[int, str | None]:
        with self.motor.begin() as conn:
            if not self._sesion(conn, session):
                return 401, None
            persona = self._participacion(conn, session.account_id)
            if persona is None or (respuesta.comentario is not None and not persona.investiga):
                return 403, None
            huella = self._huella(respuesta)
            previa: bytes | None = conn.execute(
                text("""
                    SELECT request_fingerprint FROM checkin_response
                    WHERE participant_id = :participante AND request_key = :clave
                """),
                {"participante": persona.participante, "clave": clave},
            ).scalar_one_or_none()
            if previa is not None:
                return (200, None) if hmac.compare_digest(huella, previa) else (409, "idempotency_conflict")
            item = None
            if respuesta.modulo is not None:
                item = conn.execute(
                    text("""
                        SELECT v.item_id FROM content_version v JOIN content_item i ON i.id = v.item_id
                        WHERE i.slug = :slug AND v.status = 'publicada' FOR SHARE OF v
                    """),
                    {"slug": respuesta.modulo},
                ).scalar_one_or_none()
                if item is None:
                    return 404, None
            periodo = None
            if respuesta.tipo is TipoCheckin.ESTRES:
                periodo = persona.ahora.astimezone(BOGOTA).date()
            elif respuesta.tipo is TipoCheckin.PRACTICA:
                periodo = _lunes(persona.ahora)
            datos = persona.parametros() | {"item": item, "tipo": respuesta.tipo, "periodo": periodo}
            oferta = _oferta_pendiente(conn, datos)
            if oferta is None:
                return 409, "checkin_window"
            conn.execute(
                text("""
                    INSERT INTO checkin_response (offer_id, participant_id, kind, request_key, request_fingerprint,
                                                  value, sentiment)
                    VALUES (:oferta, :participante, :tipo, :clave, :huella, :valor, :sentimiento)
                """),
                datos
                | {
                    "oferta": oferta,
                    "clave": clave,
                    "huella": huella,
                    "valor": respuesta.valor,
                    "sentimiento": clasificar(respuesta.comentario) if respuesta.comentario else None,
                },
            )
            if self.evaluar_estres is not None and respuesta.tipo is TipoCheckin.ESTRES and respuesta.valor is not None:
                self.evaluar_estres(conn, persona.participante, persona.estudio, persona.cohorte)
            return 201, None

    def _huella(self, respuesta: RespuestaCheckin) -> bytes:
        cuerpo = json.dumps((respuesta.tipo, respuesta.modulo, respuesta.valor, respuesta.comentario))
        return hmac.digest(self.secret, b"checkin:" + cuerpo.encode(), "sha256")

    @staticmethod
    def _evento(
        conn: Connection,
        persona: Participacion,
        tipo: str,
        item: UUID | None = None,
        version: UUID | None = None,
        segundos: int | None = None,
    ) -> None:
        conn.execute(
            text("""
                INSERT INTO study_activity (participant_id, study_id, cohort_id, kind, item_id, version_id,
                                            occurred_at, local_day, estimated_seconds)
                VALUES (:participante, :estudio, :cohorte, :tipo, :item, :version, :ahora, :dia, :segundos)
                ON CONFLICT DO NOTHING
            """),
            persona.parametros() | {"tipo": tipo, "item": item, "version": version, "segundos": segundos},
        )


def _medianoche(dia: date) -> datetime:
    return datetime.combine(dia, time.min, tzinfo=BOGOTA)


def _lunes(ahora: datetime) -> date:
    dia = ahora.astimezone(BOGOTA).date()
    return dia - timedelta(days=dia.weekday())


def _oferta_pendiente(conn: Connection, datos: dict[str, object]) -> UUID | None:
    oferta: UUID | None = conn.execute(
        text("""
            SELECT o.id FROM checkin_offer o
            WHERE o.participant_id = :participante AND o.cohort_id = :cohorte AND o.kind = :tipo
              AND o.item_id IS NOT DISTINCT FROM CAST(:item AS uuid)
              AND o.period IS NOT DISTINCT FROM CAST(:periodo AS date) AND o.expires_at > clock_timestamp()
              AND NOT EXISTS (SELECT 1 FROM checkin_response r WHERE r.offer_id = o.id)
        """),
        datos,
    ).scalar_one_or_none()
    return oferta
