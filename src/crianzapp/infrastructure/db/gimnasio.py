"""Retos y otorgamiento de insignias en la cuenta del participante (S12)."""

import json
from dataclasses import asdict, replace
from datetime import date, tzinfo
from typing import Any

from sqlalchemy import Connection, Engine, text

from crianzapp.calendario import dia_local
from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona
from crianzapp.domain.gimnasio.banco import Banco, ItemGimnasio, RespuestaInvalida, corregir, para_el_cliente
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.checkins import Participacion, participacion_vigente, sesion_activa


class GimnasioPostgres:
    def __init__(self, motor: Engine, banco: Banco, synthetic: bool, zona: tzinfo | None = None) -> None:
        if not banco.items:
            raise ValueError("El banco del gimnasio está vacío")
        self.motor = motor
        self.banco = banco
        self.synthetic = synthetic
        self.zona = zona or resolver_zona(ZONA_POR_DEFECTO)

    def _acceso(self, conn: Connection, sesion: SesionAutorizada) -> tuple[int, Participacion | None]:
        if not sesion_activa(conn, sesion):
            return 401, None
        persona = participacion_vigente(conn, sesion.account_id, self.synthetic)
        return (200, persona) if persona is not None else (403, None)

    def _dia(self, persona: Participacion) -> date:
        return dia_local(persona.ahora, self.zona)

    def reto(self, sesion: SesionAutorizada) -> tuple[int, dict[str, Any] | None]:
        with self.motor.begin() as conn:
            estado, persona = self._acceso(conn, sesion)
            if persona is None:
                return estado, None
            hoy = self._dia(persona)
            item = self.banco.items[hoy.toordinal() % len(self.banco.items)]
            params = {"p": persona.participante, "dia": hoy, "version": self.banco.version}
            conn.execute(
                text("""
                    INSERT INTO gym_challenge (participant_id, local_day, bank_version, item_definition, possibilities)
                    VALUES (:p, :dia, :version, CAST(:item AS jsonb), CAST(:opciones AS jsonb))
                    ON CONFLICT DO NOTHING
                """),
                params | {"item": json.dumps(asdict(item)), "opciones": json.dumps(self.banco.necesidades)},
            )
            reto = conn.execute(
                text("""
                    SELECT c.item_definition, c.possibilities, i.feedback
                    FROM gym_challenge c LEFT JOIN gym_attempt i USING (participant_id, local_day)
                    WHERE c.participant_id = :p AND c.local_day = :dia
                """),
                params,
            ).one()
            return 200, {
                "item": para_el_cliente(ItemGimnasio(**reto.item_definition)),
                "necesidades": dict(reto.possibilities),
                "previa": reto.feedback,
            }

    def responder(self, sesion: SesionAutorizada, id_item: str, respuesta: object) -> tuple[int, dict[str, Any] | None]:
        with self.motor.begin() as conn:
            estado, persona = self._acceso(conn, sesion)
            if persona is None:
                return estado, None
            hoy = self._dia(persona)
            params = {"p": persona.participante, "dia": hoy}
            fila = conn.execute(
                text("""
                    SELECT c.bank_version, c.item_definition, c.possibilities, i.submitted, i.feedback
                    FROM gym_challenge c LEFT JOIN gym_attempt i USING (participant_id, local_day)
                    WHERE c.participant_id = :p AND c.local_day = :dia
                """),
                params,
            ).one_or_none()
            if fila is None or fila.item_definition["id"] != id_item:
                return 409, None
            if fila.feedback is not None:
                coincide = type(fila.submitted) is type(respuesta) and fila.submitted == respuesta
                return (200, dict(fila.feedback) | {"insignias_nuevas": []}) if coincide else (409, None)
            item = ItemGimnasio(**fila.item_definition)
            banco = replace(self.banco, version=fila.bank_version, items=(item,), necesidades=dict(fila.possibilities))
            try:
                resultado = asdict(corregir(banco, id_item, respuesta))
            except RespuestaInvalida:
                return 400, None
            conn.execute(
                text("""
                    INSERT INTO gym_attempt (participant_id, local_day, principle, submitted, feedback)
                    VALUES (:p, :dia, :principio, CAST(:respuesta AS jsonb), CAST(:resultado AS jsonb))
                """),
                params
                | {
                    "principio": item.principio,
                    "respuesta": json.dumps(respuesta),
                    "resultado": json.dumps(resultado),
                },
            )
            _, _, nuevas = self._progreso(conn, persona, sesion)
            return 200, resultado | {"insignias_nuevas": nuevas}

    def progreso(self, sesion: SesionAutorizada) -> tuple[int, dict[str, Any]]:
        with self.motor.begin() as conn:
            estado, persona = self._acceso(conn, sesion)
            if persona is None:
                return estado, {}
            avances, obtenidas, _ = self._progreso(conn, persona, sesion)
            return 200, {"avances": avances, "obtenidas": obtenidas, "insignias": self.banco.insignias}

    def _progreso(
        self, conn: Connection, persona: Participacion, sesion: SesionAutorizada
    ) -> tuple[dict[str, int], frozenset[str], list[str]]:
        params = {"p": persona.participante, "cuenta": sesion.account_id, "dia": self._dia(persona)}
        totales = conn.execute(
            text("""
                SELECT count(*) AS todos, count(*) FILTER (WHERE principle = 'conexion') AS conexion
                FROM gym_attempt WHERE participant_id = :p
            """),
            params,
        ).one()
        regulacion = conn.execute(
            text("""
                SELECT
                    EXISTS (
                        SELECT 1 FROM content_item i JOIN content_version v ON v.item_id = i.id
                        WHERE i.principle = 'empoderamiento' AND v.status = 'publicada'
                    ) AND NOT EXISTS (
                        SELECT 1 FROM content_item i JOIN content_version v ON v.item_id = i.id
                        WHERE i.principle = 'empoderamiento' AND v.status = 'publicada' AND NOT EXISTS (
                            SELECT 1 FROM content_completion m WHERE m.item_id = i.id AND m.account_id = :cuenta
                        )
                    ) AS modulos,
                    (SELECT count(*) FROM checkin_response WHERE participant_id = :p AND value IS NOT NULL) AS checkins
            """),
            params,
        ).one()
        avances = {
            "primer-paso": totales.todos,
            "guardian-conexion": totales.conexion,
            "maestro-regulacion": int(regulacion.modulos) + min(regulacion.checkins, 5),
        }
        nuevas = []
        for insignia in self.banco.insignias:
            if avances.get(insignia.codigo, 0) < insignia.meta:
                continue
            nueva = conn.execute(
                text("""
                    INSERT INTO gym_badge (participant_id, code, granted_on) VALUES (:p, :c, :dia)
                    ON CONFLICT DO NOTHING RETURNING code
                """),
                params | {"c": insignia.codigo},
            ).scalar_one_or_none()
            if nueva:
                nuevas.append(insignia.nombre)
        obtenidas = conn.execute(text("SELECT code FROM gym_badge WHERE participant_id = :p"), params).scalars()
        return avances, frozenset(obtenidas), nuevas
