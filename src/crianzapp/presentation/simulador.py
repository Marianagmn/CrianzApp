"""Simulador de role-play en la web (S11, RC-16), detrás de bandera (ADR-008, ADR-011).

Solo se registra si `create_app(simulador=...)` recibe los escenarios. El estado de
cada práctica vive en memoria, por sesión y con expiración, como el chat (ADR-010):
no se guarda el texto que escribe el cuidador, solo puntajes de la rúbrica.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from flask import Blueprint, Flask, abort, jsonify, make_response, render_template, request
from flask.typing import ResponseReturnValue

from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.simulador.motor import MAX_CARACTERES, Escenario, Sesion, TurnoInvalido, pista, responder
from crianzapp.presentation.auth import principal, principal_sesion
from crianzapp.presentation.biblioteca import NOMBRES
from crianzapp.presentation.trazabilidad import error_api

TTL = 30 * 60


class Practicas:
    """Sesiones de práctica en memoria del proceso, con expiración por inactividad."""

    def __init__(self, ttl: float = TTL) -> None:
        self.ttl = ttl
        self._datos: dict[tuple[str, str], tuple[float, Sesion]] = {}
        self._candado = threading.Lock()

    def obtener(self, clave: tuple[str, str], escenario: Escenario) -> Sesion:
        with self._candado:
            ahora = time.monotonic()
            for k in [k for k, (t, _) in self._datos.items() if ahora - t > self.ttl]:
                del self._datos[k]
            return self._datos.get(clave, (ahora, Sesion(escenario)))[1]

    def guardar(self, clave: tuple[str, str], sesion: Sesion) -> None:
        with self._candado:
            self._datos[clave] = (time.monotonic(), sesion)

    def borrar(self, clave: tuple[str, str]) -> None:
        with self._candado:
            self._datos.pop(clave, None)


def registrar(app: Flask, escenarios: tuple[Escenario, ...], consentimiento: Consentimiento, borrador: bool) -> None:
    por_id = {e.id: e for e in escenarios}
    practicas = Practicas()
    html = Blueprint("simulador", __name__)
    api = Blueprint("simulador_api", __name__, url_prefix="/api/v1/simulador")

    def con_servicio() -> None:
        if not consentimiento.vigente(principal(), Finalidad.SERVICE):
            abort(403)

    def escenario_o_404(id_: str) -> Escenario:
        if id_ not in por_id:
            abort(404)
        return por_id[id_]

    @html.get("/practicar")
    def indice() -> ResponseReturnValue:
        con_servicio()
        respuesta = make_response(
            render_template("simulador/indice.html", escenarios=escenarios, nombres=NOMBRES, borrador=borrador)
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @html.get("/practicar/<id_>")
    def practica(id_: str) -> ResponseReturnValue:
        con_servicio()
        escenario = escenario_o_404(id_)
        practicas.borrar((principal_sesion().digest, id_))  # abrir la página empieza de cero
        respuesta = make_response(
            render_template("simulador/practica.html", escenario=escenario, maximo=MAX_CARACTERES, borrador=borrador)
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    def _turno_json(turno: Any, sesion: Sesion) -> dict[str, Any]:
        return {
            "reaccion": turno.reaccion,
            "estado": turno.estado.value,
            "lo_hiciste": list(turno.lo_hiciste),
            "prueba": list(turno.prueba),
            "evitar": list(turno.a_evitar),
            "terminado": turno.terminado,
            "seguridad": turno.seguridad,
            "turno": sesion.turnos,
        }

    @api.post("/<id_>/turnos")
    def turno(id_: str) -> ResponseReturnValue:
        if not consentimiento.vigente(principal(), Finalidad.SERVICE):
            return error_api(403)
        if id_ not in por_id:
            return error_api(404)
        request.max_content_length = 4096
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict) or set(datos) != {"respuesta"} or not isinstance(datos["respuesta"], str):
            return error_api(400)
        clave = (principal_sesion().digest, id_)
        sesion = practicas.obtener(clave, por_id[id_])
        try:
            nueva, resultado = responder(sesion, datos["respuesta"])
        except TurnoInvalido:
            return error_api(400, "invalid_turn")
        practicas.guardar(clave, nueva)
        return jsonify(_turno_json(resultado, nueva))

    @api.post("/<id_>/pista")
    def dar_pista(id_: str) -> ResponseReturnValue:
        if not consentimiento.vigente(principal(), Finalidad.SERVICE):
            return error_api(403)
        if id_ not in por_id:
            return error_api(404)
        return jsonify(pista=pista(practicas.obtener((principal_sesion().digest, id_), por_id[id_])))

    app.register_blueprint(html)
    app.register_blueprint(api)
