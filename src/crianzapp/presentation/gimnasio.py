"""Reto del día y progreso privado sobre el banco de Mariana."""

from flask import Blueprint, Flask, abort, jsonify, make_response, render_template, url_for
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.infrastructure.db.gimnasio import GimnasioPostgres
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(app: Flask, gimnasio: GimnasioPostgres) -> None:
    html = Blueprint("gimnasio", __name__)
    api = Blueprint("gimnasio_api", __name__, url_prefix="/api/v1/gimnasio")

    @html.get("/gimnasio")
    def reto() -> ResponseReturnValue:
        estado, datos = gimnasio.reto(principal_sesion())
        if datos is None:
            abort(estado)
        respuesta = make_response(
            render_template(
                "gimnasio/reto.html", **datos, api=url_for("gimnasio_api.responder"), borrador=gimnasio.banco.borrador
            )
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @html.get("/gimnasio/progreso")
    def progreso() -> ResponseReturnValue:
        estado, datos = gimnasio.progreso(principal_sesion())
        if estado != 200:
            abort(estado)
        respuesta = make_response(render_template("gimnasio/progreso.html", **datos))
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @api.post("/respuestas")
    def responder() -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = entrada("item", "respuesta")
        if not isinstance(datos["item"], str):
            return error_api(400)
        estado, resultado = gimnasio.responder(sesion, datos["item"], datos["respuesta"])
        if resultado is None:
            return error_api(estado)
        return jsonify(resultado)

    @api.errorhandler(SQLAlchemyError)
    def no_disponible(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("gimnasio_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @html.errorhandler(SQLAlchemyError)
    def error_html(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("gimnasio_bd request_id=%s error=%s", request_id(), type(error).__name__)
        abort(503)

    app.register_blueprint(html)
    app.register_blueprint(api)
