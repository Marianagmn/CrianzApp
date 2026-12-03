"""Rutas del muro con moderación sintética y alcance de estudio/cohorte."""

from uuid import UUID

from flask import Blueprint, Flask, abort, jsonify, make_response, render_template, request
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.infrastructure.db.muro import MuroPostgres
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.fase4 import mostrar_muro
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(app: Flask, muro: MuroPostgres, identidad: IdentidadPostgres, clave: bytes) -> None:
    html = Blueprint("muro", __name__)
    api = Blueprint("muro_api", __name__, url_prefix="/api/v1/muro")

    def _limite(accion: str, cuenta: UUID) -> None:
        if not identidad.limit(clave, f"muro|{accion}|ip|{request.remote_addr}", 100, 60):
            abort(429)
        tope = {"publicar": 5, "reaccionar": 20, "reportar": 5}[accion]
        if not identidad.limit(clave, f"muro|{accion}|cuenta|{cuenta}", tope, 60):
            abort(429)

    @html.get("/muro")
    def feed() -> ResponseReturnValue:
        estado, publicaciones, pregunta = muro.feed(principal_sesion())
        if estado != 200:
            abort(estado)
        return mostrar_muro(publicaciones, pregunta)

    @html.get("/equipo/muro")
    def cola() -> ResponseReturnValue:
        estado, datos = muro.cola(principal_sesion())
        if estado != 200:
            abort(estado)
        respuesta = make_response(render_template("muro/cola.html", publicaciones=datos))
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        return respuesta

    @api.post("/publicaciones")
    def publicar() -> ResponseReturnValue:
        sesion = principal_sesion()
        _limite("publicar", sesion.account_id)
        datos = entrada("tipo", "texto", "anonima")
        if (
            not isinstance(datos["tipo"], str)
            or not isinstance(datos["texto"], str)
            or type(datos["anonima"]) is not bool
        ):
            return error_api(400)
        estado, id_ = muro.publicar(sesion, datos["tipo"], datos["texto"], datos["anonima"], UUID(request_id()))
        return (jsonify(id=id_), 201) if id_ is not None else error_api(estado)

    @api.post("/publicaciones/<uuid:id_>/reacciones")
    def reaccionar(id_: UUID) -> ResponseReturnValue:
        sesion = principal_sesion()
        _limite("reaccionar", sesion.account_id)
        datos = entrada("tipo")
        if not isinstance(datos["tipo"], str):
            return error_api(400)
        estado, n = muro.interaccion(sesion, id_, datos["tipo"], UUID(request_id()))
        return jsonify(conteo=n) if estado == 200 else error_api(estado)

    @api.post("/publicaciones/<uuid:id_>/reportes")
    def reportar(id_: UUID) -> ResponseReturnValue:
        sesion = principal_sesion()
        _limite("reportar", sesion.account_id)
        entrada()
        estado, _ = muro.interaccion(sesion, id_, None, UUID(request_id()))
        return ("", 204) if estado == 204 else error_api(estado)

    @api.post("/publicaciones/<uuid:id_>/moderacion")
    def moderar(id_: UUID) -> ResponseReturnValue:
        sesion = principal_sesion()
        accion = entrada("accion")["accion"]
        if not isinstance(accion, str):
            return error_api(400)
        estado = muro.moderar(sesion, id_, accion, UUID(request_id()))
        return ("", 204) if estado == 204 else error_api(estado)

    @api.post("/cohortes/<uuid:id_>/preguntas")
    def pregunta(id_: UUID) -> ResponseReturnValue:
        sesion = principal_sesion()
        texto = entrada("texto")["texto"]
        if not isinstance(texto, str):
            return error_api(400)
        estado = muro.pregunta(sesion, id_, texto, UUID(request_id()))
        return ("", 201) if estado == 201 else error_api(estado)

    @api.errorhandler(SQLAlchemyError)
    def error_bd(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("muro_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @html.errorhandler(SQLAlchemyError)
    def error_html(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("muro_bd request_id=%s error=%s", request_id(), type(error).__name__)
        abort(503)

    app.register_blueprint(html)
    app.register_blueprint(api)
