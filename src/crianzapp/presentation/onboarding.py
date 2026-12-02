"""Pantalla de caracterización multipaso (S4, RC-02, wireframe 1b).

La vista solo muestra las preguntas del esquema vigente. Leer y guardar las
respuestas va por la API de Julián (`/api/v1/me/onboarding`), que resuelve en
el servidor el participante, la cohorte, el consentimiento y la auditoría.
"""

from __future__ import annotations

from flask import Blueprint, abort, current_app, make_response, render_template
from flask.typing import ResponseReturnValue
from flask_login import current_user

bp = Blueprint("onboarding", __name__)

CLAVE_ESQUEMA = "crianzapp.esquema_onboarding"


@bp.get("/caracterizacion")
def caracterizacion() -> ResponseReturnValue:
    if not current_user.is_authenticated:
        abort(401)
    esquema = current_app.extensions.get(CLAVE_ESQUEMA)
    if esquema is None:
        abort(404)
    pagina = render_template("onboarding/caracterizacion.html", esquema=esquema, orden=list(esquema.campos))
    respuesta = make_response(pagina)
    respuesta.headers["Cache-Control"] = "no-store"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    return respuesta
