"""Simulador guionizado del cuidador con estado de sesión compartido."""

from uuid import UUID

from flask import Blueprint, Flask, abort, jsonify, make_response, render_template, request
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.simulador.motor import MAX_CARACTERES, Escenario
from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.infrastructure.db.practicas import PracticasPostgres
from crianzapp.presentation.auth import principal, principal_sesion
from crianzapp.presentation.biblioteca import NOMBRES
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(
    app: Flask,
    escenarios: tuple[Escenario, ...],
    consentimiento: Consentimiento,
    borrador: bool,
    practicas: PracticasPostgres,
    identidad: IdentidadPostgres,
    clave: bytes,
) -> None:
    por_id = {e.id: e for e in escenarios}
    html = Blueprint("simulador", __name__)
    api = Blueprint("simulador_api", __name__, url_prefix="/api/v1/simulador")

    def con_servicio() -> None:
        if not consentimiento.vigente(principal(), Finalidad.SERVICE):
            abort(403)

    def escenario_o_404(id_: str) -> Escenario:
        if id_ not in por_id:
            abort(404)
        return por_id[id_]

    def limite(accion: str, cuenta: UUID) -> None:
        if not identidad.limit(clave, f"simulador|{accion}|ip|{request.remote_addr}", 90, 60):
            abort(429)
        maximo = {"abrir": 8, "turno": 24, "pista": 20}[accion]
        if not identidad.limit(clave, f"simulador|{accion}|cuenta|{cuenta}", maximo, 60):
            abort(429)

    @api.errorhandler(SQLAlchemyError)
    def error_bd(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("simulador_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @html.errorhandler(SQLAlchemyError)
    def error_html(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("simulador_bd request_id=%s error=%s", request_id(), type(error).__name__)
        abort(503)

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
        if request.method == "HEAD":
            return "", 200, {"Cache-Control": "no-store"}
        sesion = principal_sesion()
        limite("abrir", sesion.account_id)
        estado, identificador = practicas.abrir(sesion, id_)
        if identificador is None:
            abort(estado)
        respuesta = make_response(
            render_template(
                "simulador/practica.html",
                escenario=escenario,
                practica=identificador,
                maximo=MAX_CARACTERES,
                borrador=borrador,
            )
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @api.post("/<id_>/turnos")
    def turno(id_: str) -> ResponseReturnValue:
        sesion = principal_sesion()
        escenario = escenario_o_404(id_)
        limite("turno", sesion.account_id)
        request.max_content_length = 4096
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict) or set(datos) != {"respuesta"} or not isinstance(datos["respuesta"], str):
            return error_api(400)
        try:
            practica = UUID(request.headers.get("X-Practice-ID", ""))
            clave = UUID(request.headers.get("Idempotency-Key", ""))
        except ValueError:
            return error_api(400)
        estado, resultado = practicas.turno(sesion, practica, escenario, clave, datos["respuesta"])
        if resultado is None:
            return error_api(estado, "invalid_turn" if estado == 400 else None)
        return jsonify(resultado)

    @api.post("/<id_>/pista")
    def dar_pista(id_: str) -> ResponseReturnValue:
        sesion = principal_sesion()
        escenario = escenario_o_404(id_)
        limite("pista", sesion.account_id)
        try:
            practica = UUID(request.headers.get("X-Practice-ID", ""))
        except ValueError:
            return error_api(400)
        estado, contenido = practicas.pista(sesion, practica, escenario)
        if contenido is None:
            return error_api(estado)
        return jsonify(pista=contenido)

    app.register_blueprint(html)
    app.register_blueprint(api)
