"""Correlación de solicitudes y formato común de errores API."""

from uuid import uuid4

from flask import Flask, Response, g, jsonify, request
from werkzeug.exceptions import HTTPException

MENSAJES = {
    400: ("invalid_request", "Solicitud inválida."),
    401: ("unauthorized", "No fue posible autenticar la solicitud."),
    403: ("forbidden", "Acceso no autorizado."),
    404: ("not_found", "Recurso no disponible."),
    405: ("method_not_allowed", "Método no permitido."),
    409: ("conflict", "La versión solicitada no está vigente."),
    413: ("too_large", "Solicitud demasiado grande."),
    415: ("unsupported_media_type", "Formato no admitido."),
    429: ("rate_limited", "Demasiadas solicitudes. Intenta más tarde."),
    500: ("internal_error", "No fue posible completar la solicitud."),
    503: ("unavailable", "Esta función aún no está disponible."),
}


def request_id() -> str:
    if "request_id" not in g:
        g.request_id = str(uuid4())
    return str(g.request_id)


def es_api() -> bool:
    return request.path.startswith("/api/v1/")


def error_api(status: int, code: str | None = None) -> Response:
    default, message = MENSAJES.get(status, ("request_error", "No fue posible completar la solicitud."))
    response = jsonify(error={"code": code or default, "message": message, "request_id": request_id()})
    response.status_code = status
    return response


def registrar(app: Flask) -> None:
    @app.after_request
    def cabeceras(response: Response) -> Response:
        response.headers["X-Request-ID"] = request_id()
        if es_api() or (request.blueprint in {"identidad", "authz"}):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.errorhandler(HTTPException)
    def error_http(error: HTTPException) -> Response | HTTPException:
        if not es_api() or error.code is None:
            return error
        response = error_api(error.code)
        if "Allow" in error.get_response().headers:
            response.headers["Allow"] = error.get_response().headers["Allow"]
        return response
