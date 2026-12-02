"""Aplicaciones reales (create_app) por entorno, con rutas que solo existen en estas pruebas."""

import secrets

import pytest
from flask import render_template_string, request, session

from crianzapp import create_app
from crianzapp.config import cargar_configuracion

# Puerto 1: estas pruebas no usan la base de datos.
BASE_SINTETICA = "postgresql://crianzapp_app:sintetica@127.0.0.1:1/{}"


def crear(entorno: str = "desarrollo", **extra: str):
    base = "crianzapp_pruebas" if entorno == "pruebas" else "crianzapp"
    variables = {
        "CRIANZAPP_ENTORNO": entorno,
        "SECRET_KEY": secrets.token_hex(32),
        "DATABASE_URL": BASE_SINTETICA.format(base),
        "CRIANZAPP_HOSTS_PERMITIDOS": "crianzapp.example,localhost",
        **extra,
    }
    app = create_app(cargar_configuracion(variables))
    _rutas_de_prueba(app)
    return app


def _rutas_de_prueba(app):
    """Rutas exclusivas de las pruebas: no existen en la aplicación real."""

    @app.get("/_prueba/formulario")
    def formulario():
        return render_template_string('<form method="post"><input name="csrf_token" value="{{ csrf_token() }}"></form>')

    @app.post("/_prueba/formulario")
    def enviar():
        return "recibido"

    @app.get("/_prueba/nonce")
    def nonce():
        return render_template_string("{{ csp_nonce() }}")

    @app.get("/_prueba/sesion")
    def con_sesion():
        session["visto"] = True
        return "ok"

    @app.get("/_prueba/esquema")
    def esquema():
        return request.scheme


@pytest.fixture
def desarrollo():
    return crear("desarrollo")


@pytest.fixture
def produccion():
    return crear("produccion")
