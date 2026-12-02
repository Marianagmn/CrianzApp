"""Aplicación real (create_app) con configuración de pruebas sintética."""

import secrets

import pytest

from crianzapp import create_app
from crianzapp.config import cargar_configuracion

# Valores sintéticos. La clave se genera en cada ejecución: no hay ningún
# literal con forma de secreto en el repositorio (gitleaks lo bloquearía).
VARIABLES_PRUEBAS = {
    "CRIANZAPP_ENTORNO": "pruebas",
    "SECRET_KEY": secrets.token_hex(32),
    # Puerto 1: nadie escucha. Estas pruebas no usan la base (las de PostgreSQL real están en tests/db).
    "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
}


@pytest.fixture
def configuracion():
    return cargar_configuracion(VARIABLES_PRUEBAS)


@pytest.fixture
def app(configuracion):
    return create_app(configuracion)


@pytest.fixture
def cliente(app):
    return app.test_client()
