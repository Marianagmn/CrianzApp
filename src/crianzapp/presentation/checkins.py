"""Endpoint autenticado de check-ins (RF-11, S7)."""

from uuid import UUID

from flask import Blueprint, Flask, jsonify, request
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.checkins import RespuestaCheckin
from crianzapp.infrastructure.db.checkins import ActividadPostgres
from crianzapp.presentation.auth import principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(app: Flask, actividad: ActividadPostgres) -> None:
    api = Blueprint("checkins_api", __name__, url_prefix="/api/v1")

    @api.post("/checkins")
    def crear() -> ResponseReturnValue:
        session = principal_sesion()
        request.max_content_length = 4096
        try:
            clave = UUID(request.headers.get("Idempotency-Key", ""))
            respuesta = RespuestaCheckin.validar(request.get_json(silent=True))
        except (TypeError, ValueError):
            return error_api(400)
        try:
            estado, codigo = actividad.responder(session, clave, respuesta)
        except SQLAlchemyError as error:
            app.logger.error("checkin_bd request_id=%s error=%s", request_id(), type(error).__name__)
            return error_api(503)
        if estado in (200, 201):
            return jsonify(guardado=True), estado
        return error_api(estado, codigo)

    app.register_blueprint(api)
