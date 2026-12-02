"""Cuestionarios programados y exportación seudonimizada para investigación."""

from uuid import UUID

from flask import Blueprint, Flask, abort, jsonify, make_response, render_template, request, url_for
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.infrastructure.db.exportacion import ExportacionesPostgres
from crianzapp.infrastructure.db.instrumentos import InstrumentosPostgres
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.csv_seguro import descargar_csv
from crianzapp.presentation.trazabilidad import error_api, request_id


def registrar(app: Flask, instrumentos: InstrumentosPostgres, exportaciones: ExportacionesPostgres) -> None:
    html = Blueprint("instrumentos", __name__)
    api = Blueprint("instrumentos_api", __name__, url_prefix="/api/v1")

    @api.errorhandler(SQLAlchemyError)
    def error_bd(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("instrumentos_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @html.errorhandler(SQLAlchemyError)
    def error_html(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("instrumentos_bd request_id=%s error=%s", request_id(), type(error).__name__)
        abort(503)

    @html.get("/instrumentos")
    @html.get("/instrumentos/<codigo>")
    def cuestionario(codigo: str | None = None) -> ResponseReturnValue:
        estado, disponibles = instrumentos.disponibles(principal_sesion(), codigo)
        if estado != 200:
            abort(estado)
        if codigo is None:
            salida = make_response(render_template("instrumentos/disponibles.html", disponibles=disponibles))
        else:
            if len(disponibles) != 1:
                abort(404)
            ventana = disponibles[0]
            salida = make_response(
                render_template(
                    "instrumentos/cuestionario.html",
                    instrumento=ventana.instrumento,
                    fase=ventana.fase,
                    api=url_for("instrumentos_api.guardar", codigo=codigo),
                )
            )
        salida.headers["Cache-Control"] = "no-store"
        return salida

    @api.post("/instrumentos/<codigo>/respuestas")
    def guardar(codigo: str) -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = entrada("version", "respuestas")
        if not isinstance(datos["version"], str) or not isinstance(datos["respuestas"], dict):
            return error_api(400)
        try:
            clave = UUID(request.headers.get("Idempotency-Key", ""))
        except ValueError:
            return error_api(400)
        estado, error = instrumentos.responder(sesion, codigo, datos["version"], clave, datos["respuestas"])
        if estado in (200, 201):
            return jsonify(guardado=True), estado
        return error_api(estado, error)

    @api.post("/research/exports")
    def crear_exportacion() -> ResponseReturnValue:
        sesion = principal_sesion()
        datos = entrada("estudio")
        try:
            estudio = UUID(datos["estudio"]) if isinstance(datos["estudio"], str) else None
        except ValueError:
            estudio = None
        if estudio is None:
            return error_api(400)
        estado, permiso = exportaciones.crear(sesion, estudio, UUID(request_id()))
        if permiso is None:
            return error_api(estado)
        enlace = url_for("instrumentos_api.exportar", permiso=permiso.id)
        return jsonify(descarga=enlace, vence=permiso.vence.isoformat()), 201, {"Location": enlace}

    @api.get("/research/exports/<uuid:permiso>")
    def exportar(permiso: UUID) -> ResponseReturnValue:
        estado, filas = exportaciones.descargar(principal_sesion(), permiso, UUID(request_id()))
        if estado != 200:
            return error_api(estado)
        encabezado = ["participante", "cohorte", "instrumento", "version", "etapa", "total", "subescalas", "respuestas"]
        return descargar_csv("instrumentos.csv", [encabezado, *filas])

    @api.delete("/research/exports/<uuid:permiso>")
    def revocar(permiso: UUID) -> ResponseReturnValue:
        estado = exportaciones.revocar(principal_sesion(), permiso, UUID(request_id()))
        return ("", 204) if estado == 204 else error_api(estado)

    app.register_blueprint(html)
    app.register_blueprint(api)
