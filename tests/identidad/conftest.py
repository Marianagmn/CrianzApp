"""App real (create_app) sin base de datos: las pantallas públicas de identidad no la usan."""

import importlib.util
import secrets
import sys
from pathlib import Path

import pytest

from crianzapp import create_app
from crianzapp.config import cargar_configuracion

_spec = importlib.util.spec_from_file_location(
    "accesibilidad_identidad", Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad  # dataclass lo necesita registrado
_spec.loader.exec_module(accesibilidad)


@pytest.fixture
def app():
    return create_app(
        cargar_configuracion(
            {
                "CRIANZAPP_ENTORNO": "pruebas",
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
            }
        )
    )


@pytest.fixture
def cliente(app):
    return app.test_client()
