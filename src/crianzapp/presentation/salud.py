"""Endpoints técnicos para el orquestador (Docker, Railway): vivo y listo.

- /health/live: el proceso responde. No toca dependencias.
- /health/ready: además, cada dependencia registrada responde (p. ej. la base de datos).

Las respuestas son mínimas a propósito: ni versiones, ni variables, ni detalle
del error (que queda en el log del servidor).
"""

from __future__ import annotations

from collections.abc import Callable

from flask import Blueprint, Flask, current_app, jsonify
from flask.typing import ResponseReturnValue

bp = Blueprint("salud", __name__, url_prefix="/health")

CLAVE_COMPROBACIONES = "crianzapp.comprobaciones"
# Una comprobación devuelve True si su dependencia responde; nunca lanza hacia la vista.
Comprobacion = Callable[[], bool]


def registrar(app: Flask) -> None:
    app.extensions.setdefault(CLAVE_COMPROBACIONES, {})
    app.register_blueprint(bp)


def agregar_comprobacion(app: Flask, nombre: str, comprobacion: Comprobacion) -> None:
    """La infraestructura registra aquí lo que /health/ready debe verificar."""
    app.extensions[CLAVE_COMPROBACIONES][nombre] = comprobacion


def comprobar_dependencias(app: Flask) -> list[str]:
    """Nombres de las comprobaciones que fallaron (vacío si todo está listo)."""
    fallidas = []
    for nombre, comprobacion in app.extensions[CLAVE_COMPROBACIONES].items():
        try:
            correcta = comprobacion()
        except Exception:
            app.logger.exception("La comprobación %s lanzó una excepción", nombre)
            correcta = False
        if not correcta:
            fallidas.append(nombre)
    return fallidas


@bp.get("/live")
def vivo() -> ResponseReturnValue:
    return jsonify(estado="vivo")


@bp.get("/ready")
def listo() -> ResponseReturnValue:
    if comprobar_dependencias(current_app):
        return jsonify(estado="no_listo"), 503
    return jsonify(estado="listo")
