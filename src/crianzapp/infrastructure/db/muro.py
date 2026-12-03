"""Muro del estudio. El feed consulta solo publicaciones visibles en su cohorte."""

import hmac
import re
import unicodedata
from datetime import datetime, tzinfo
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.application.assistant.seguridad import redactar
from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.calendario import lunes_local
from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.domain.muro.modelo import MAX_CARACTERES, REACCIONES, TIPOS, Estado, PreguntaSemanal, Publicacion
from crianzapp.domain.safety.riesgo import clasificar_riesgo
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.checkins import Participacion, participacion_vigente, sesion_activa

_ACCIONES = {
    "aprobar": (Estado.APROBADA, Accion.WALL_APPROVE),
    "rechazar": (Estado.RECHAZADA, Accion.WALL_REJECT),
    "ocultar": (Estado.OCULTA, Accion.WALL_HIDE),
    "bloquear": (Estado.OCULTA, Accion.WALL_BLOCK),
}
_ENLACE = re.compile(r"(?:\bwww\.|\bhttps?://|\b[a-z0-9-]+\.(?:com|org|edu|gov|net|co)\b)", re.I)


def texto_publicable(texto: str) -> str | None:
    normalizado = " ".join(unicodedata.normalize("NFKC", texto).split())
    if not 1 <= len(normalizado) <= MAX_CARACTERES:
        return None
    if any(unicodedata.category(c).startswith("C") or c in "<>" for c in normalizado):
        return None
    if _ENLACE.search(normalizado) or redactar(normalizado)[1] or clasificar_riesgo(normalizado):
        return None
    return normalizado


class MuroPostgres:
    def __init__(self, motor: Engine, synthetic: bool, clave: str, zona: tzinfo | None = None) -> None:
        self.motor = motor
        self.synthetic = synthetic
        self.zona = zona or resolver_zona(ZONA_POR_DEFECTO)
        self.clave = clave.encode()

    def _participante(self, conn: Connection, sesion: SesionAutorizada) -> tuple[int, Participacion | None]:
        if not sesion_activa(conn, sesion):
            return 401, None
        persona = participacion_vigente(conn, sesion.account_id, self.synthetic)
        if persona is None:
            return 403, None
        bloqueado = conn.execute(
            text("SELECT 1 FROM wall_block WHERE cohort_id = :cohorte AND participant_id = :participante"),
            persona.parametros(),
        ).scalar_one_or_none()
        return (403, None) if bloqueado is not None else (200, persona)

    def feed(self, sesion: SesionAutorizada) -> tuple[int, list[Publicacion], PreguntaSemanal | None]:
        with self.motor.begin() as conn:
            estado, persona = self._participante(conn, sesion)
            if persona is None:
                return estado, [], None
            filas = conn.execute(
                text("""
                    SELECT p.id, p.kind, p.body, p.anonymous, p.alias, p.created_at,
                        coalesce((
                            SELECT jsonb_object_agg(kind, n) FROM (
                                SELECT kind, count(*) AS n FROM wall_reaction WHERE post_id = p.id GROUP BY kind
                            ) reacciones
                        ), '{}'::jsonb) AS reacciones
                    FROM wall_post p
                    WHERE p.cohort_id = :cohorte AND p.status = 'aprobada'
                      AND wall_service_active(p.participant_id, p.cohort_id, :sintetico)
                      AND NOT EXISTS (
                          SELECT 1 FROM wall_block b
                          WHERE b.cohort_id = p.cohort_id AND b.participant_id = p.participant_id
                      )
                    ORDER BY p.created_at DESC, p.id LIMIT 100
                """),
                persona.parametros() | {"sintetico": self.synthetic},
            )
            publicaciones = [
                Publicacion(
                    str(p.id),
                    p.kind,
                    p.body,
                    p.anonymous,
                    p.alias,
                    str(p.id),
                    Estado.APROBADA,
                    p.created_at,
                    p.reacciones,
                )
                for p in filas
            ]
            lunes = lunes_local(persona.ahora, self.zona)
            pregunta = conn.execute(
                text("SELECT body FROM wall_question WHERE cohort_id = :cohorte AND week_start = :lunes"),
                persona.parametros() | {"lunes": lunes},
            ).scalar_one_or_none()
            return 200, publicaciones, PreguntaSemanal(lunes.isocalendar().week, pregunta) if pregunta else None

    def publicar(
        self, sesion: SesionAutorizada, tipo: str, texto: str, anonima: bool, correlacion: UUID
    ) -> tuple[int, UUID | None]:
        publicable = texto_publicable(texto)
        if tipo not in TIPOS or publicable is None:
            return 400, None
        with self.motor.begin() as conn:
            estado, persona = self._participante(conn, sesion)
            if persona is None:
                return estado, None
            alias = (
                None
                if anonima
                else "Familia "
                + hmac.digest(self.clave, f"muro|{persona.cohorte}|{persona.participante}".encode(), "sha256").hex()[
                    :10
                ]
            )
            publicacion: UUID = conn.execute(
                text("""
                    INSERT INTO wall_post (participant_id, study_id, cohort_id, kind, body, anonymous, alias)
                    VALUES (:participante, :estudio, :cohorte, :tipo, :texto, :anonima, :alias) RETURNING id
                """),
                persona.parametros() | {"tipo": tipo, "texto": publicable, "anonima": anonima, "alias": alias},
            ).scalar_one()
            insertar(conn, Evento(Accion.WALL_POST, Objeto.WALL_POST, sesion.account_id, correlacion, publicacion))
            return 201, publicacion

    def interaccion(
        self, sesion: SesionAutorizada, publicacion: UUID, reaccion: str | None, correlacion: UUID
    ) -> tuple[int, int]:
        if reaccion is not None and reaccion not in REACCIONES:
            return 400, 0
        with self.motor.begin() as conn:
            estado, persona = self._participante(conn, sesion)
            if persona is None:
                return estado, 0
            params = persona.parametros() | {"id": publicacion, "sintetico": self.synthetic}
            post = conn.execute(
                text("""
                    SELECT status FROM wall_post WHERE id = :id AND cohort_id = :cohorte
                      AND wall_service_active(participant_id, cohort_id, :sintetico) FOR UPDATE
                """),
                params,
            ).scalar_one_or_none()
            if post != Estado.APROBADA:
                return 404, 0
            if reaccion is None:
                conn.execute(
                    text("""
                        INSERT INTO wall_report (post_id, participant_id) VALUES (:id, :participante)
                        ON CONFLICT DO NOTHING
                    """),
                    params,
                )
                conn.execute(text("UPDATE wall_post SET status = 'oculta' WHERE id = :id"), params)
                insertar(
                    conn, Evento(Accion.WALL_REPORT, Objeto.WALL_POST, sesion.account_id, correlacion, publicacion)
                )
                return 204, 0
            conn.execute(
                text("""
                    INSERT INTO wall_reaction (post_id, participant_id, kind) VALUES (:id, :participante, :reaccion)
                    ON CONFLICT DO NOTHING
                """),
                params | {"reaccion": reaccion},
            )
            n = conn.execute(
                text("SELECT count(*) FROM wall_reaction WHERE post_id = :id AND kind = :reaccion"),
                {"id": publicacion, "reaccion": reaccion},
            ).scalar_one()
            return 200, int(n)

    @staticmethod
    def _estudios_moderados(conn: Connection, actor: UUID) -> list[UUID]:
        return list(
            conn.execute(
                text("""
                SELECT DISTINCT study_id FROM role_grant WHERE account_id = :actor AND role = 'moderator'
                  AND revoked_at IS NULL AND starts_at <= statement_timestamp()
                  AND (ends_at IS NULL OR ends_at > statement_timestamp())
            """),
                {"actor": actor},
            ).scalars()
        )

    def cola(self, sesion: SesionAutorizada) -> tuple[int, list[Publicacion]]:
        with self.motor.begin() as conn:
            if not sesion_activa(conn, sesion):
                return 401, []
            estudios = self._estudios_moderados(conn, sesion.account_id)
            if not estudios:
                return 404, []
            filas = conn.execute(
                text("""
                    SELECT id, kind, body, status, created_at
                    FROM wall_post WHERE study_id = ANY(:estudios) AND status <> 'rechazada'
                    ORDER BY (status = 'aprobada'), created_at, id LIMIT 100
                """),
                {"estudios": estudios},
            )
            return 200, [
                Publicacion(str(p.id), p.kind, p.body, True, None, str(p.id), Estado(p.status), p.created_at)
                for p in filas
            ]

    def moderar(self, sesion: SesionAutorizada, objetivo: UUID, accion: str, correlacion: UUID) -> int:
        if accion not in _ACCIONES:
            return 400
        with self.motor.begin() as conn:
            if not sesion_activa(conn, sesion):
                return 401
            estudios = self._estudios_moderados(conn, sesion.account_id)
            post = conn.execute(
                text("""
                    SELECT participant_id, cohort_id, status FROM wall_post
                    WHERE id = :id AND study_id = ANY(:estudios) FOR UPDATE
                """),
                {"id": objetivo, "estudios": estudios},
            ).one_or_none()
            if post is None:
                return 404
            estado, evento = _ACCIONES[accion]
            datos = {"id": objetivo, "cohorte": post.cohort_id, "p": post.participant_id, "estado": estado}
            if accion == "bloquear":
                conn.execute(
                    text("""
                        INSERT INTO wall_block (cohort_id, participant_id) VALUES (:cohorte, :p) ON CONFLICT DO NOTHING
                    """),
                    datos,
                )
                conn.execute(
                    text("""
                        UPDATE wall_post SET status = 'oculta'
                        WHERE cohort_id = :cohorte AND participant_id = :p AND status IN ('aprobada', 'pendiente')
                    """),
                    datos,
                )
            else:
                if post.status == estado:
                    return 204
                if post.status == Estado.RECHAZADA or (accion == "ocultar" and post.status != Estado.APROBADA):
                    return 409
                if (
                    accion == "aprobar"
                    and conn.execute(
                        text("SELECT 1 FROM wall_block WHERE cohort_id = :cohorte AND participant_id = :p"), datos
                    ).scalar_one_or_none()
                ):
                    return 409
                conn.execute(text("UPDATE wall_post SET status = :estado WHERE id = :id"), datos)
            insertar(conn, Evento(evento, Objeto.WALL_POST, sesion.account_id, correlacion, objetivo, "moderator"))
            return 204

    def pregunta(self, sesion: SesionAutorizada, cohorte: UUID, texto: str, correlacion: UUID) -> int:
        limpio = texto_publicable(texto)
        if limpio is None:
            return 400
        with self.motor.begin() as conn:
            if not sesion_activa(conn, sesion):
                return 401
            estudios = self._estudios_moderados(conn, sesion.account_id)
            if not conn.execute(
                text("SELECT id FROM program_cohort WHERE id = :id AND study_id = ANY(:estudios)"),
                {"id": cohorte, "estudios": estudios},
            ).scalar_one_or_none():
                return 404
            ahora: datetime = conn.execute(text("SELECT clock_timestamp()")).scalar_one()
            nueva = conn.execute(
                text("""
                    INSERT INTO wall_question (cohort_id, week_start, body)
                    VALUES (:cohorte, :lunes, :texto)
                    ON CONFLICT DO NOTHING RETURNING id
                """),
                {"cohorte": cohorte, "texto": limpio, "lunes": lunes_local(ahora, self.zona)},
            ).scalar_one_or_none()
            if nueva is None:
                return 409
            insertar(
                conn, Evento(Accion.WALL_QUESTION, Objeto.COHORT, sesion.account_id, correlacion, cohorte, "moderator")
            )
            return 201
