"""Biblioteca de micro-módulos para el cuidador (S5, RC-05, RC-06, RF-06/07).

- Privada: sin sesión, 401; sin el consentimiento de servicio vigente, se pide
  aceptarlo (la biblioteca es parte del servicio).
- Solo contenido publicado: un borrador, una versión en revisión o un módulo
  retirado responden 404, igual que un slug que no existe (T-CONTENT).
- «Marcar como completado» va por la API con CSRF; es idempotente.
"""

from __future__ import annotations

from uuid import UUID

from flask import Blueprint, Flask, abort, make_response, render_template
from flask.typing import ResponseReturnValue

from crianzapp.application.content.biblioteca import Biblioteca, ModuloNoDisponible
from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.content.modelo import ORDEN_PRINCIPIOS, Principio
from crianzapp.presentation.auth import principal
from crianzapp.presentation.trazabilidad import error_api

NOMBRES = {
    Principio.CONEXION: "Conexión",
    Principio.EMPODERAMIENTO: "Empoderamiento",
    Principio.CORRECCION: "Corrección",
}
DESCRIPCIONES = {
    Principio.CONEXION: "Fortalecer el vínculo: atención, juego y presencia.",
    Principio.EMPODERAMIENTO: "Cuidar el cuerpo y el entorno para que pueda regularse.",
    Principio.CORRECCION: "Enseñar otra forma de actuar, con calma y respeto.",
}


def registrar(app: Flask, biblioteca: Biblioteca, consentimiento: Consentimiento) -> None:
    html = Blueprint("biblioteca", __name__)
    api = Blueprint("biblioteca_api", __name__, url_prefix="/api/v1/content")

    def cuidador() -> UUID:
        return principal()  # 401 sin sesión

    def privada(plantilla: str, **contexto: object) -> ResponseReturnValue:
        account = cuidador()
        if not consentimiento.vigente(account, Finalidad.SERVICE):
            respuesta = make_response(render_template("biblioteca/sin_servicio.html"), 403)
        else:
            contexto["completados"] = biblioteca.completados(account)
            respuesta = make_response(render_template(plantilla, nombres=NOMBRES, **contexto))
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @html.get("/biblioteca")
    def indice() -> ResponseReturnValue:
        cuidador()  # la sesión antes que cualquier consulta
        modulos = biblioteca.todos()
        por_principio = {p: [m for m in modulos if m.item.principio is p] for p in ORDEN_PRINCIPIOS}
        return privada("biblioteca/indice.html", por_principio=por_principio, descripciones=DESCRIPCIONES)

    @html.get("/biblioteca/<principio>")
    def principio(principio: str) -> ResponseReturnValue:
        cuidador()
        try:
            elegido = Principio(principio)
        except ValueError:
            abort(404)
        return privada(
            "biblioteca/principio.html",
            principio=elegido,
            descripcion=DESCRIPCIONES[elegido],
            modulos=biblioteca.por_principio(elegido),
        )

    @html.get("/biblioteca/modulo/<slug>")
    def modulo(slug: str) -> ResponseReturnValue:
        cuidador()  # primero la sesión: sin ella, 401 y no 404
        try:
            elegido = biblioteca.modulo(slug)
        except ModuloNoDisponible:
            abort(404)
        return privada("biblioteca/modulo.html", modulo=elegido)

    @api.post("/modules/<slug>/completion")
    def completar(slug: str) -> ResponseReturnValue:
        account = cuidador()
        if not consentimiento.vigente(account, Finalidad.SERVICE):
            return error_api(403)
        try:
            biblioteca.completar(account, slug)
        except ModuloNoDisponible:
            return error_api(404)
        return "", 204

    app.register_blueprint(html)
    app.register_blueprint(api)
