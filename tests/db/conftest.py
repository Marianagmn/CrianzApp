"""PostgreSQL real y desechable para las pruebas de persistencia.

Necesitan CRIANZAPP_PRUEBAS_DATABASE_URL (una base cuyo nombre contenga «prueba»
o «test»: estas pruebas crean y borran datos). Sin ella se omiten, salvo con
CRIANZAPP_EXIGIR_POSTGRES=1 (así corre la CI), donde fallan: nunca quedan en
verde sin haber tocado PostgreSQL.
"""

import os
import secrets

import pytest
from sqlalchemy import text

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import base_de_datos


@pytest.fixture(scope="session")
def url_postgres():
    url = os.environ.get("CRIANZAPP_PRUEBAS_DATABASE_URL", "")
    if not url:
        motivo = "Sin CRIANZAPP_PRUEBAS_DATABASE_URL: no hay PostgreSQL de pruebas"
        if os.environ.get("CRIANZAPP_EXIGIR_POSTGRES") == "1":
            pytest.fail(motivo + " y CRIANZAPP_EXIGIR_POSTGRES=1 lo exige")
        pytest.skip(motivo)
    return url


@pytest.fixture
def variables(url_postgres):
    return {"CRIANZAPP_ENTORNO": "pruebas", "SECRET_KEY": secrets.token_hex(32), "DATABASE_URL": url_postgres}


@pytest.fixture
def app(variables):
    aplicacion = create_app(cargar_configuracion(variables))
    yield aplicacion
    base_de_datos(aplicacion).motor.dispose()


@pytest.fixture
def tabla_de_prueba(app):
    """Tabla temporal de la prueba, en la base desechable; se borra al terminar."""
    motor = base_de_datos(app).motor
    with motor.begin() as conexion:
        conexion.execute(text("CREATE TABLE prueba_transacciones (valor text NOT NULL)"))
    yield "prueba_transacciones"
    with motor.begin() as conexion:
        conexion.execute(text("DROP TABLE prueba_transacciones"))
