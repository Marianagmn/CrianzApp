"""Programación y respuestas de instrumentos, con autorización transaccional."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.domain.instruments.escalas import Instrumento, RespuestaInvalida, puntuar
from crianzapp.infrastructure.db.checkins import Participacion, participacion_vigente, sesion_activa
from crianzapp.infrastructure.instrumentos import desde_definicion

FASES = frozenset({"pre", "post", "seguimiento"})


@dataclass(frozen=True)
class Ventana:
    id: UUID
    fase: str
    instrumento: Instrumento


def programar(
    conn: Connection, cohorte: UUID, instrumento: Instrumento, fase: str, apertura: datetime, cierre: datetime
) -> None:
    if fase not in FASES or apertura.tzinfo is None or cierre.tzinfo is None or apertura >= cierre:
        raise ValueError("Etapa o ventana inválida")
    datos = {
        "cohorte": cohorte,
        "codigo": instrumento.codigo,
        "version": instrumento.version,
        "fase": fase,
        "apertura": apertura,
        "cierre": cierre,
        "definicion": json.dumps(asdict(instrumento), ensure_ascii=False),
    }
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:cohorte AS text) || CAST(:codigo AS text), 10))"),
        datos,
    )
    conn.execute(
        text("""
            INSERT INTO instrument_version (code, version, definition)
            VALUES (:codigo, :version, CAST(:definicion AS jsonb))
            ON CONFLICT (code, version) DO NOTHING
        """),
        datos,
    )
    version = conn.execute(
        text("""
            SELECT id, definition = CAST(:definicion AS jsonb) AS coincide
            FROM instrument_version WHERE code = :codigo AND version = :version
        """),
        datos,
    ).one()
    if not version.coincide:
        raise ValueError("La definición cambió. Asigna una nueva versión.")
    anterior = conn.execute(
        text("""
            SELECT phase, instrument_version_id, opens_at, closes_at FROM instrument_schedule
            WHERE cohort_id = :cohorte AND code = :codigo
              AND (phase = :fase OR (opens_at < :cierre AND closes_at > :apertura))
        """),
        datos,
    ).all()
    if anterior:
        if len(anterior) == 1 and tuple(anterior[0]) == (fase, version.id, apertura, cierre):
            return
        raise ValueError("La etapa ya existe o se cruza con otra ventana.")
    creada = conn.execute(
        text("""
            INSERT INTO instrument_schedule (study_id, cohort_id, code, instrument_version_id,
                                             phase, opens_at, closes_at)
            SELECT study_id, id, :codigo, :def, :fase, :apertura, :cierre
            FROM program_cohort WHERE id = :cohorte
            RETURNING id
        """),
        datos | {"def": version.id},
    ).scalar_one_or_none()
    if creada is None:
        raise ValueError("La cohorte no existe")


class InstrumentosPostgres:
    def __init__(self, motor: Engine, synthetic: bool) -> None:
        self.motor = motor
        self.synthetic = synthetic

    def _autorizar(self, conn: Connection, session: SesionAutorizada) -> tuple[int, Participacion | None]:
        if not sesion_activa(conn, session):
            return 401, None
        persona = participacion_vigente(conn, session.account_id, self.synthetic)
        if persona is None or not persona.investiga:
            return 403, None
        return 200, persona

    @staticmethod
    def _abiertas(conn: Connection, persona: Participacion, codigo: str | None = None) -> list[Any]:
        return list(
            conn.execute(
                text("""
                SELECT s.id, s.phase, v.version, v.definition, (r.schedule_id IS NOT NULL) AS respondida
                FROM instrument_schedule s JOIN instrument_version v ON v.id = s.instrument_version_id
                LEFT JOIN instrument_response r ON r.schedule_id = s.id AND r.participant_id = :p
                WHERE s.cohort_id = :cohorte AND (CAST(:codigo AS text) IS NULL OR s.code = :codigo)
                  AND s.opens_at <= clock_timestamp() AND s.closes_at > clock_timestamp()
                ORDER BY s.opens_at, s.code
            """),
                {"p": persona.participante, "cohorte": persona.cohorte, "codigo": codigo},
            )
        )

    def disponibles(self, session: SesionAutorizada, codigo: str | None = None) -> tuple[int, list[Ventana]]:
        with self.motor.begin() as conn:
            estado, persona = self._autorizar(conn, session)
            if persona is None:
                return estado, []
            ventanas = [
                Ventana(fila.id, fila.phase, desde_definicion(fila.definition))
                for fila in self._abiertas(conn, persona, codigo)
                if not fila.respondida
            ]
            return 200, ventanas

    def responder(
        self, session: SesionAutorizada, codigo: str, version: str, clave: UUID, respuestas: dict[str, object]
    ) -> tuple[int, str | None]:
        with self.motor.begin() as conn:
            estado, persona = self._autorizar(conn, session)
            if persona is None:
                return estado, None
            anterior = conn.execute(
                text("""
                    SELECT s.code, v.version, r.answers FROM instrument_response r
                    JOIN instrument_schedule s ON s.id = r.schedule_id
                    JOIN instrument_version v ON v.id = s.instrument_version_id
                    WHERE r.participant_id = :p AND r.request_key = :clave
                """),
                {"p": persona.participante, "clave": clave},
            ).one_or_none()
            if anterior is not None:
                coincide = (
                    anterior.code == codigo
                    and anterior.version == version
                    and all(type(v) is int for v in respuestas.values())
                    and anterior.answers == respuestas
                )
                return (200, None) if coincide else (409, "idempotency_conflict")
            ventanas = self._abiertas(conn, persona, codigo)
            if len(ventanas) != 1 or ventanas[0].respondida:
                return 409, "instrument_window"
            fila = ventanas[0]
            if fila.version != version:
                return 409, "instrument_version"
            instrumento = desde_definicion(fila.definition)
            try:
                puntaje = puntuar(instrumento, respuestas)
            except RespuestaInvalida:
                return 400, None
            guardada = conn.execute(
                text("""
                    INSERT INTO instrument_response (schedule_id, participant_id, request_key,
                                                     answers, total, subscales)
                    SELECT id, :p, :clave, CAST(:respuestas AS jsonb), :total, CAST(:subescalas AS jsonb)
                    FROM instrument_schedule WHERE id = :id AND closes_at > clock_timestamp()
                    ON CONFLICT DO NOTHING RETURNING schedule_id
                """),
                {
                    "id": fila.id,
                    "p": persona.participante,
                    "clave": clave,
                    "respuestas": json.dumps(respuestas),
                    "total": puntaje.total,
                    "subescalas": json.dumps(puntaje.subescalas),
                },
            ).scalar_one_or_none()
            return (201, None) if guardada is not None else (409, "instrument_window")
