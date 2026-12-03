"""Formularios y API para apoyo voluntario en el entorno de pruebas."""

from collections.abc import Mapping
from dataclasses import asdict
from datetime import UTC
from uuid import UUID, uuid4

from flask import Blueprint, Flask, abort, jsonify, make_response, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.apoyo import Canal, Categoria, Gestion, Horario, Preferencias
from crianzapp.infrastructure.db.apoyo import ApoyoPostgres, Solicitud
from crianzapp.presentation.auth import entrada, principal_sesion
from crianzapp.presentation.trazabilidad import error_api, request_id

CATEGORIAS = {"programa": "Orientación sobre el programa", "practica": "Apoyo con una práctica", "otro": "Otro apoyo"}
HORARIOS = {"manana": "Por la mañana", "tarde": "Por la tarde", "sin_preferencia": "Sin preferencia"}
CANALES = {"plataforma": "En la plataforma", "llamada": "Preferencia de llamada"}
ESTADOS = {"recibida": "Recibida", "asignada": "Asignada", "cerrada": "Cerrada", "cancelada": "Cancelada"}
CAMPOS = ("categoria", "horario", "canal")
ERRORES = {
    400: "Revisa el tipo de apoyo y las preferencias.",
    409: "Ya hay una solicitud abierta o los datos de ese envío cambiaron.",
    429: "Alcanzaste el límite de solicitudes para este período.",
}


def _preferencias(datos: Mapping[str, object], clave: str) -> tuple[Preferencias, UUID]:
    categoria, horario, canal = (datos[campo] for campo in CAMPOS)
    if not isinstance(categoria, str) or not isinstance(horario, str) or not isinstance(canal, str):
        raise ValueError("Preferencias no válidas")
    return Preferencias(Categoria(categoria), Horario(horario), Canal(canal)), UUID(clave)


def _json(fila: Solicitud) -> dict[str, object]:
    datos = asdict(fila) | {"id": str(fila.id), "estado": fila.estado, "plazo_confirmado": False}
    for nombre in ("creada", "asignada", "cerrada", "cancelada"):
        valor = getattr(fila, nombre)
        datos[nombre] = valor.astimezone(UTC).isoformat() if valor is not None else None
    return datos


def registrar(app: Flask, apoyo: ApoyoPostgres) -> None:
    html = Blueprint("apoyo", __name__)
    api = Blueprint("apoyo_api", __name__, url_prefix="/api/v1")
    etiquetas = {"categorias": CATEGORIAS, "horarios": HORARIOS, "canales": CANALES, "estados": ESTADOS, "utc": UTC}

    def crear(datos: Mapping[str, object], clave: str) -> tuple[int, Solicitud | None]:
        sesion = principal_sesion()
        try:
            preferencias, identificador = _preferencias(datos, clave)
        except (ValueError, TypeError, KeyError):
            return 400, None
        return apoyo.crear(sesion, preferencias, identificador, UUID(request_id()))

    def gestionar(ticket: UUID, valor: object) -> int:
        sesion = principal_sesion()
        if not isinstance(valor, str):
            return 400
        try:
            accion = Gestion(valor)
        except (ValueError, TypeError):
            return 400
        return apoyo.gestionar(sesion, ticket, accion, UUID(request_id()))

    @html.errorhandler(SQLAlchemyError)
    def error_html(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("apoyo_bd request_id=%s error=%s", request_id(), type(error).__name__)
        abort(503)

    @api.errorhandler(SQLAlchemyError)
    def error_json(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("apoyo_bd request_id=%s error=%s", request_id(), type(error).__name__)
        return error_api(503)

    @html.route("/mi-cuenta/apoyo", methods=["GET", "POST"])
    def cuidador() -> ResponseReturnValue:
        error = None
        codigo = 200
        if request.method == "POST":
            codigo, solicitud = crear(request.form, request.form.get("clave", ""))
            if solicitud is not None:
                return redirect(url_for("apoyo.cuidador", recibido=solicitud.id), code=303)
            if codigo not in ERRORES:
                abort(codigo)
            error = ERRORES[codigo]
        estado, filas = apoyo.propias(principal_sesion())
        if estado not in (200, 403):
            abort(estado)
        confirmada = any(str(f.id) == request.args.get("recibido") for f in filas)
        respuesta = make_response(
            render_template(
                "apoyo/cuidador.html",
                filas=filas,
                clave=uuid4(),
                error=error,
                permitido=estado == 200,
                confirmada=confirmada,
                **etiquetas,
            ),
            codigo if estado == 200 else estado,
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @html.get("/equipo/apoyo")
    def cola() -> ResponseReturnValue:
        estado, filas = apoyo.equipo(principal_sesion(), UUID(request_id()))
        if estado != 200:
            abort(estado)
        respuesta = make_response(render_template("apoyo/cola.html", filas=filas, **etiquetas))
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @html.post("/equipo/apoyo/<uuid:ticket>")
    def transicion(ticket: UUID) -> ResponseReturnValue:
        estado = gestionar(ticket, request.form.get("accion"))
        if estado != 204:
            abort(estado)
        return redirect(url_for("apoyo.cola"), code=303)

    @api.get("/support/requests")
    def propias() -> ResponseReturnValue:
        estado, filas = apoyo.propias(principal_sesion())
        if estado != 200:
            return error_api(estado)
        return jsonify(solicitudes=[_json(f) for f in filas]), 200, {"Cache-Control": "no-store"}

    @api.post("/support/requests")
    def solicitar() -> ResponseReturnValue:
        estado, solicitud = crear(entrada(*CAMPOS), request.headers.get("Idempotency-Key", ""))
        if solicitud is None:
            return error_api(estado)
        return jsonify(_json(solicitud)), estado, {"Cache-Control": "no-store"}

    @api.get("/team/support-requests")
    def listado() -> ResponseReturnValue:
        estado, filas = apoyo.equipo(principal_sesion(), UUID(request_id()))
        if estado != 200:
            return error_api(estado)
        datos = [_json(f.solicitud) | {"participante": str(f.participante), "propia": f.propia} for f in filas]
        return jsonify(solicitudes=datos), 200, {"Cache-Control": "no-store"}

    @api.post("/team/support-requests/<uuid:ticket>/transition")
    def cambiar(ticket: UUID) -> ResponseReturnValue:
        estado = gestionar(ticket, entrada("accion")["accion"])
        return ("", 204) if estado == 204 else error_api(estado)

    app.register_blueprint(html)
    app.register_blueprint(api)
