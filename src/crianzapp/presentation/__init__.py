"""Capa de presentación: blueprints, plantillas y manejo de errores en HTML.

Se conecta a la aplicación con una sola llamada desde `create_app()`:

    from crianzapp.presentation import registrar
    registrar(app)

La aplicación debe crearse con `Flask("crianzapp")` (o desde el paquete), para
que Flask encuentre `crianzapp/templates` y `crianzapp/static`. Esta capa no
lee configuración ni secretos: eso es responsabilidad de la composición.
"""

from __future__ import annotations

from datetime import date

from flask import Flask, render_template, request, url_for
from werkzeug.routing import BuildError

from crianzapp.presentation.onboarding import bp as onboarding_bp
from crianzapp.presentation.publico import bp as publico_bp
from crianzapp.presentation.trazabilidad import error_api, es_api

# Navegación principal: (endpoint, texto). El orden es el del menú.
NAVEGACION = (
    ("publico.inicio", "Inicio"),
    ("publico.marco_tbri", "Marco TBRI"),
    ("publico.transparencia", "Transparencia de la IA"),
    ("biblioteca.indice", "Biblioteca"),
    ("asistente.pantalla", "Asistente"),
)


def registrar(app: Flask) -> None:
    """Registra los blueprints de la capa web, los errores en HTML y el contexto común."""
    app.register_blueprint(publico_bp)
    app.register_blueprint(onboarding_bp)
    app.register_error_handler(401, _sin_sesion)
    app.register_error_handler(403, _sin_permiso)
    app.register_error_handler(404, _no_encontrado)
    app.register_error_handler(500, _error_interno)
    app.context_processor(_contexto_comun)
    app.add_template_filter(porcentaje)


def porcentaje(valor: float | None, decimales: int = 1) -> str:
    """Porcentaje con coma decimal (es-CO); None se muestra como «Oculto»."""
    if valor is None:
        return "Oculto"
    return f"{valor:.{decimales}f} %".replace(".", ",")


def _contexto_comun() -> dict:
    def url_si_existe(endpoint: str, **valores) -> str | None:
        """URL del endpoint, o None si todavía no existe (p. ej. el registro antes de S3)."""
        try:
            return url_for(endpoint, **valores)
        except BuildError:
            return None

    return {
        # Solo los enlaces cuyo endpoint ya existe: el menú crece con cada semana sin romperse.
        "navegacion": [(endpoint, texto, url) for endpoint, texto in NAVEGACION if (url := url_si_existe(endpoint))],
        "endpoint_actual": request.endpoint,
        "url_si_existe": url_si_existe,
        "anio_actual": date.today().year,
    }


def _sin_sesion(_error):
    # Una página HTML que pide sesión invita a ingresar; la API sigue respondiendo JSON.
    if es_api():
        return error_api(401)
    return render_template("errores/401.html"), 401


def _sin_permiso(_error):
    if es_api():
        return error_api(403)
    return render_template("errores/403.html"), 403


def _no_encontrado(_error):
    if es_api():
        return error_api(404)
    return render_template("errores/404.html"), 404


def _error_interno(_error):
    # Nunca se muestra el detalle del error al usuario; queda en los logs del servidor.
    if es_api():
        return error_api(500)
    return render_template("errores/500.html"), 500
