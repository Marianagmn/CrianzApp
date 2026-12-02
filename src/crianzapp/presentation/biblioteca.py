"""Biblioteca de micro-módulos para el cuidador (S5, RC-05, RC-06, RF-06/07).

- Privada: sin sesión, 401; sin el consentimiento de servicio vigente, se pide
  aceptarlo (la biblioteca es parte del servicio).
- Solo contenido publicado: un borrador, una versión en revisión o un módulo
  retirado responden 404, igual que un slug que no existe (T-CONTENT).
- «Marcar como completado» va por la API con CSRF; es idempotente.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from flask import Blueprint, Flask, abort, make_response, render_template, request, url_for
from flask.typing import ResponseReturnValue

from crianzapp.application.checkins import TipoCheckin
from crianzapp.application.content.archivos import AlmacenArchivos
from crianzapp.application.content.biblioteca import Biblioteca, Completitud, ModuloNoDisponible
from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.content.modelo import ORDEN_PRINCIPIOS, Principio, Video
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.presentation.auth import principal, principal_sesion
from crianzapp.presentation.seguridad import permitir_marcos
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


def registrar(
    app: Flask,
    biblioteca: Biblioteca,
    consentimiento: Consentimiento,
    almacen: AlmacenArchivos | None = None,
    recurso_de: Callable[[UUID], tuple[Any, bool] | None] | None = None,
    abrir_modulo: Callable[[SesionAutorizada, UUID, UUID], frozenset[TipoCheckin]] | None = None,
) -> None:
    html = Blueprint("biblioteca", __name__)
    api = Blueprint("biblioteca_api", __name__, url_prefix="/api/v1/content")

    def url_recurso(recurso: str, vista_previa: bool = False) -> str:
        """Recursos del equipo en static/contenido; los subidos (S5) por su ruta con permisos."""
        if recurso.startswith("archivos/"):
            endpoint = "editorial.archivo" if vista_previa else "biblioteca.archivo"
            return url_for(endpoint, recurso=recurso.removeprefix("archivos/").rsplit(".", 1)[0])
        return url_for("static", filename="contenido/" + recurso)

    app.jinja_env.globals["url_recurso"] = url_recurso

    @html.get("/biblioteca/archivos/<uuid:recurso>")
    def archivo(recurso: UUID) -> ResponseReturnValue:
        """Solo recursos usados por una versión publicada, para cuentas con servicio vigente."""
        account = cuidador()
        if not consentimiento.vigente(account, Finalidad.SERVICE):
            abort(403)
        encontrado = recurso_de(recurso) if recurso_de else None
        if almacen is None or encontrado is None or not encontrado[1]:
            abort(404)  # borradores y recursos sueltos no existen para el cuidador
        from crianzapp.presentation.editorial import servir_recurso

        return servir_recurso(almacen, encontrado[0])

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
        videos = {f"https://{urlsplit(b.url).hostname}" for b in elegido.version.bloques if isinstance(b, Video)}
        if videos:
            permitir_marcos(*videos)  # frame-src solo en esta respuesta y solo con dominios aprobados
        ofertas: frozenset[TipoCheckin] = frozenset()
        if abrir_modulo is not None and request.method == "GET":
            ofertas = abrir_modulo(principal_sesion(), elegido.item.id, elegido.version.id)
        puede_comentar = TipoCheckin.MODULO in ofertas and consentimiento.vigente(cuidador(), Finalidad.RESEARCH)
        return privada("biblioteca/modulo.html", modulo=elegido, ofertas=ofertas, puede_comentar=puede_comentar)

    @api.post("/modules/<slug>/completion")
    def completar(slug: str) -> ResponseReturnValue:
        cuidador()  # 401 sin sesión
        resultado = biblioteca.completar_vigente(principal_sesion(), slug, consentimiento.synthetic)
        if resultado is Completitud.SIN_SESION:
            return error_api(401)
        if resultado is Completitud.SIN_CONSENTIMIENTO:
            return error_api(403)
        if resultado is Completitud.NO_DISPONIBLE:
            return error_api(404)
        return "", 204

    app.register_blueprint(html)
    app.register_blueprint(api)
