"""Comportamiento cuando PostgreSQL no está: la app arranca y /ready lo dice, sin detalles."""

import secrets
import time

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import Base, base_de_datos

INALCANZABLE = "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas"


def _app():
    return create_app(
        cargar_configuracion(
            {"CRIANZAPP_ENTORNO": "pruebas", "SECRET_KEY": secrets.token_hex(32), "DATABASE_URL": INALCANZABLE}
        )
    )


def test_crear_la_app_no_abre_conexiones():
    app = _app()  # no lanza aunque no haya base

    assert base_de_datos(app).motor.pool.checkedout() == 0


def test_ready_responde_503_rapido_y_sin_detalle():
    app = _app()
    inicio = time.monotonic()
    respuesta = app.test_client().get("/health/ready")

    assert respuesta.status_code == 503
    assert respuesta.get_json() == {"estado": "no_listo"}
    assert time.monotonic() - inicio < 10
    assert app.test_client().get("/health/live").status_code == 200


def test_los_metadatos_usan_la_convencion_de_nombres():
    assert Base.metadata.naming_convention["pk"] == "pk_%(table_name)s"
