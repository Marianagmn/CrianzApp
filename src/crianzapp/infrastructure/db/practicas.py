"""Estado de práctica y reintentos compartidos entre instancias Flask."""

import hmac
import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.escalamiento import aviso_escalamiento
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.domain.simulador.motor import Escenario, EstadoNino, Sesion, TurnoInvalido, pista, responder
from crianzapp.infrastructure.db.checkins import sesion_activa
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones
from crianzapp.infrastructure.db.senales import SenalesPostgres

LOGGER = logging.getLogger(__name__)


class PracticasPostgres:
    def __init__(
        self, motor: Engine, revision: str, synthetic: bool, clave: str, senales: SenalesPostgres | None
    ) -> None:
        self.motor = motor
        self.revision = revision
        self.synthetic = synthetic
        self.clave = clave.encode()
        self.senales = senales

    def _autorizar(self, conn: Connection, sesion: SesionAutorizada) -> int:
        if not sesion_activa(conn, sesion):
            return 401
        bloquear_catalogo(conn)
        tiene_servicio = any(
            e.purpose is Finalidad.SERVICE and e.accepted and (self.synthetic or not e.draft)
            for e in elecciones(conn, sesion.account_id, self.synthetic)
        )
        return 200 if tiene_servicio else 403

    def abrir(self, sesion: SesionAutorizada, escenario: str) -> tuple[int, UUID | None]:
        with self.motor.begin() as conn:
            estado = self._autorizar(conn, sesion)
            if estado != 200:
                return estado, None
            conn.execute(
                text("""
                    DELETE FROM simulator_practice WHERE session_digest = :digest
                    AND (scenario = :escenario OR expires_at <= clock_timestamp())
                """),
                {"digest": sesion.digest, "escenario": escenario},
            )
            practica: UUID = conn.execute(
                text("""
                    INSERT INTO simulator_practice (session_digest, scenario, revision, expires_at)
                    VALUES (:digest, :escenario, :version, clock_timestamp() + interval '30 minutes') RETURNING id
                """),
                {"digest": sesion.digest, "escenario": escenario, "version": self.revision},
            ).scalar_one()
            return 201, practica

    def turno(
        self, sesion: SesionAutorizada, practica: UUID, escenario: Escenario, clave: UUID, texto: str
    ) -> tuple[int, dict[str, Any] | None]:
        with self.motor.begin() as conn:
            estado = self._autorizar(conn, sesion)
            if estado != 200:
                return estado, None
            fila = conn.execute(
                text("""
                    SELECT state, turn_count, finished, scores FROM simulator_practice
                    WHERE id = :p AND session_digest = :digest AND scenario = :escenario
                       AND revision = :version AND expires_at > clock_timestamp()
                    FOR UPDATE
                """),
                {"p": practica, "digest": sesion.digest, "escenario": escenario.id, "version": self.revision},
            ).one_or_none()
            if fila is None:
                return 404, None
            huella = hmac.digest(self.clave, b"simulador:" + texto.encode(), "sha256")
            reintento = conn.execute(
                text("""
                    SELECT fingerprint, response FROM simulator_replay WHERE practice_id = :p AND request_id = :clave
                """),
                {"p": practica, "clave": clave},
            ).one_or_none()
            if reintento is not None:
                if hmac.compare_digest(huella, reintento.fingerprint):
                    return 200, dict(reintento.response)
                return 409, None
            if fila.finished:
                return 409, None
            actual = Sesion(escenario, EstadoNino(fila.state), fila.turn_count, fila.finished, tuple(fila.scores))
            try:
                nueva, resultado = responder(actual, texto)
            except TurnoInvalido:
                return 400, None
            seguridad = resultado.seguridad
            if resultado.categoria_riesgo and self.senales is not None:
                try:
                    with conn.begin_nested():
                        registrada = self.senales.emitir_en(
                            conn, sesion.account_id, resultado.categoria_riesgo, "simulador"
                        )
                except SQLAlchemyError as error:
                    LOGGER.error("simulator_signal_failed error=%s", type(error).__name__)
                    registrada = False
                seguridad = "\n".join(filter(None, (seguridad, aviso_escalamiento(registrada, datetime.now(UTC)))))
            respuesta = {
                "reaccion": resultado.reaccion,
                "estado": resultado.estado.value,
                "lo_hiciste": list(resultado.lo_hiciste),
                "prueba": list(resultado.prueba),
                "evitar": list(resultado.a_evitar),
                "terminado": resultado.terminado,
                "seguridad": seguridad,
                "turno": nueva.turnos,
            }
            conn.execute(
                text("""
                    UPDATE simulator_practice SET state = :estado, turn_count = :turnos, finished = :fin,
                        scores = :puntajes, expires_at = clock_timestamp() + interval '30 minutes'
                    WHERE id = :p
                """),
                {
                    "p": practica,
                    "estado": nueva.estado.value,
                    "turnos": nueva.turnos,
                    "fin": nueva.terminada,
                    "puntajes": list(nueva.historial),
                },
            )
            conn.execute(
                text("""
                    INSERT INTO simulator_replay (practice_id, request_id, turn_number, fingerprint, response)
                    VALUES (:p, :clave, :numero, :huella, CAST(:respuesta AS jsonb))
                """),
                {
                    "p": practica,
                    "clave": clave,
                    "numero": actual.turnos + 1,
                    "huella": huella,
                    "respuesta": json.dumps(respuesta),
                },
            )
            return 200, respuesta

    def pista(self, sesion: SesionAutorizada, practica: UUID, escenario: Escenario) -> tuple[int, str | None]:
        with self.motor.begin() as conn:
            estado = self._autorizar(conn, sesion)
            if estado != 200:
                return estado, None
            vigente = conn.execute(
                text("""
                    SELECT id FROM simulator_practice
                    WHERE id = :p AND session_digest = :digest AND scenario = :escenario
                      AND revision = :version AND expires_at > clock_timestamp() AND NOT finished
                """),
                {"p": practica, "digest": sesion.digest, "escenario": escenario.id, "version": self.revision},
            ).scalar_one_or_none()
            return (200, pista(Sesion(escenario))) if vigente is not None else (404, None)
