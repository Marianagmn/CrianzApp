"""Cola sintética accesible para el equipo y mutaciones con CSRF."""

from uuid import UUID

from flask import Blueprint, Flask, abort, make_response, render_template
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.escalamiento import Transicion
from crianzapp.infrastructure.db.senales import SenalesPostgres
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(app: Flask, senales: SenalesPostgres) -> None:
    bp = Blueprint("senales", __name__)
    api = Blueprint("senales_api", __name__, url_prefix="/api/v1/team")

    @bp.get("/equipo/senales")
    def cola() -> ResponseReturnValue:
        sesion = principal_sesion()
        try:
            estado, filas = senales.cola(sesion, UUID(request_id()))
        except SQLAlchemyError as error:
            app.logger.error("senales_bd request_id=%s error=%s", request_id(), type(error).__name__)
            abort(503)
        if estado != 200:
            abort(estado)
        respuesta = make_response(render_template("senales/cola.html", filas=filas))
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        return respuesta

    @api.post("/signals/<uuid:senal>/transition")
    def transicion(senal: UUID) -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = entrada("accion")
        try:
            accion = Transicion(datos["accion"])
        except (TypeError, ValueError):
            return error_api(400)
        try:
            estado = senales.transicionar(sesion, senal, accion, UUID(request_id()))
        except SQLAlchemyError as error:
            app.logger.error("senales_bd request_id=%s error=%s", request_id(), type(error).__name__)
            return error_api(503)
        return ("", 204) if estado == 204 else error_api(estado)

    app.register_blueprint(bp)
    app.register_blueprint(api)
