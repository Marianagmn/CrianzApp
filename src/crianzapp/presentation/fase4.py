"""Rutas de la fase 4 que solo existen con bandera (ADR-008): muro y aterrizaje de boosters (S13).

- `/muro`: feed con solo publicaciones aprobadas (pre-moderación, SUP-11). Publicar,
  reaccionar, reportar y moderar van por la API de Julián (S13): mientras el blueprint
  `muro_api` no exista, la pantalla es de solo lectura y lo dice.
- `/b/<token>`: aterrizaje del booster. El token lo verifica el adaptador de Julián (HMAC,
  expiración, sin identidad); si es válido se registra el clic (RC-19.4) y se ofrece el módulo.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Protocol

from flask import Blueprint, Flask, abort, current_app, make_response, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError

from crianzapp.application.booster import RegistroClics, VerificadorEnlaces
from crianzapp.application.privacy.consentimiento import Consentimiento, Finalidad
from crianzapp.domain.muro.modelo import (
    MAX_CARACTERES,
    REACCIONES,
    TIPOS,
    PreguntaSemanal,
    Publicacion,
    avatar,
    visibles,
)
from crianzapp.presentation.auth import principal

_TOKEN = re.compile(r"[A-Za-z0-9_-]{16,360}(?:\.[A-Za-z0-9_-]{43})?")
# Endpoints de la API del muro (S13). Sin ellos, la pantalla no ofrece acciones que fallarían.
API_MURO = {
    "api_publicar": ("muro_api.publicar", "/api/v1/muro/publicaciones"),
    "api_reaccionar": ("muro_api.reaccionar", "/api/v1/muro/publicaciones/ID/reacciones"),
    "api_reportar": ("muro_api.reportar", "/api/v1/muro/publicaciones/ID/reportes"),
}


class FuenteMuro(Protocol):
    def publicaciones(self) -> Sequence[Publicacion]: ...

    def pregunta(self) -> PreguntaSemanal | None: ...


def registrar_muro(app: Flask, fuente: FuenteMuro, consentimiento: Consentimiento) -> None:
    bp = Blueprint("muro", __name__)

    @bp.get("/muro")
    def feed() -> ResponseReturnValue:
        if not consentimiento.vigente(principal(), Finalidad.SERVICE):
            abort(403)
        return mostrar_muro(fuente.publicaciones(), fuente.pregunta())

    app.register_blueprint(bp)


def mostrar_muro(originales: Sequence[Publicacion], pregunta: PreguntaSemanal | None) -> ResponseReturnValue:
    publicaciones = visibles(originales)
    respuesta = make_response(
        render_template(
            "muro/feed.html",
            publicaciones=publicaciones,
            avatares={p.id: avatar(p.semilla_avatar) for p in publicaciones},
            pregunta=pregunta,
            tipos=TIPOS,
            reacciones=REACCIONES,
            maximo=MAX_CARACTERES,
            **{
                clave: ruta if endpoint in current_app.view_functions else None
                for clave, (endpoint, ruta) in API_MURO.items()
            },
        )
    )
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def registrar_booster(app: Flask, verificador: VerificadorEnlaces, clics: RegistroClics) -> None:
    bp = Blueprint("booster", __name__)

    @bp.errorhandler(SQLAlchemyError)
    def error_booster(error: SQLAlchemyError) -> ResponseReturnValue:
        app.logger.error("booster_bd error=%s", type(error).__name__)
        return make_response(render_template("booster/invalido.html"), 503)

    @bp.get("/b/<token>")
    def aterrizaje(token: str) -> ResponseReturnValue:
        destino = verificador.verificar(token) if _TOKEN.fullmatch(token) else None
        if destino is None:
            respuesta = make_response(render_template("booster/invalido.html"), 410)
            respuesta.headers["Cache-Control"] = "no-store"
            return respuesta
        clics.registrar(destino.booster_id)  # RC-19.4: el clic, sin identidad
        # 303 a una URL sin el token: no queda en el historial, en la barra ni en el Referer.
        salida = redirect(url_for("booster.bienvenida", modulo=destino.modulo_slug), code=303)
        salida.headers["Cache-Control"] = "no-store"
        return salida

    @bp.get("/recordatorio")
    def bienvenida() -> ResponseReturnValue:
        slug = request.args.get("modulo", "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 80:
            abort(404)
        return render_template("booster/aterrizaje.html", modulo=url_for("biblioteca.modulo", slug=slug))

    app.register_blueprint(bp)
