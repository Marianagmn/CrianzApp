"""PostgreSQL real para las pruebas de persistencia, en una base desechable por ejecución.

CRIANZAPP_PRUEBAS_DATABASE_URL apunta a un servidor local de pruebas (ver
tests/db/desechable.py). Sin ella las pruebas se omiten, salvo con
CRIANZAPP_EXIGIR_POSTGRES=1 (así corre la CI), donde fallan: nunca quedan en
verde sin haber tocado PostgreSQL.
"""

import os
import secrets
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, pool, text

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import base_de_datos, crear_motor

from .desechable import asegurar_desechable, borrar_base_desechable, crear_base_desechable, validar_servidor_de_pruebas


@pytest.fixture(scope="session")
def servidor_postgres():
    url = os.environ.get("CRIANZAPP_PRUEBAS_DATABASE_URL", "")
    if not url:
        motivo = "Sin CRIANZAPP_PRUEBAS_DATABASE_URL: no hay PostgreSQL de pruebas"
        if os.environ.get("CRIANZAPP_EXIGIR_POSTGRES") == "1":
            pytest.fail(motivo + " y CRIANZAPP_EXIGIR_POSTGRES=1 lo exige")
        pytest.skip(motivo)
    return validar_servidor_de_pruebas(url, os.environ)


@pytest.fixture(scope="session")
def url_postgres(servidor_postgres, rol_app, rol_operador):
    """URL de una base creada para esta ejecución y borrada al terminar."""
    nombre, url = crear_base_desechable(servidor_postgres)
    yield url
    borrar_base_desechable(servidor_postgres, nombre)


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
        asegurar_desechable(conexion)
        conexion.execute(text("CREATE TABLE prueba_transacciones (valor text NOT NULL)"))
    yield "prueba_transacciones"
    with motor.begin() as conexion:
        asegurar_desechable(conexion)
        conexion.execute(text("DROP TABLE prueba_transacciones"))


def _rol_de_prueba(servidor_postgres, nombre):
    """Crea el rol (NOLOGIN) solo si el servidor no lo tiene y lo borra al terminar."""
    motor = create_engine(servidor_postgres, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        existia = conexion.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": nombre}).scalar()
        if not existia:
            conexion.execute(text(f"CREATE ROLE {nombre} NOLOGIN"))
    yield nombre
    if not existia:
        with motor.connect() as conexion:
            conexion.execute(text(f"DROP ROLE {nombre}"))
    motor.dispose()


@pytest.fixture(scope="session")
def rol_app(servidor_postgres):
    """El rol crianzapp_app, creado solo para la prueba si el servidor no lo tiene."""
    yield from _rol_de_prueba(servidor_postgres, "crianzapp_app")


@pytest.fixture(scope="session")
def rol_operador(servidor_postgres):
    """El rol crianzapp_operador (solo EXECUTE de las funciones de 0008)."""
    yield from _rol_de_prueba(servidor_postgres, "crianzapp_operador")


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def esquema_onboarding():
    return None


@pytest.fixture
def catalogo_programa():
    return None


@pytest.fixture
def asistente():
    """Sin asistente por defecto (chat no disponible); tests/db/test_chat lo inyecta."""
    return None


@pytest.fixture
def identidad_app(url_postgres, variables, rol_app, monkeypatch, esquema_onboarding, catalogo_programa, asistente):
    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    admin = crear_motor(url_postgres)
    cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    web = create_app(
        cargar_configuracion(variables),
        esquema=esquema_onboarding,
        catalogo_programa=catalogo_programa,
        asistente=asistente,
    )
    engine = base_de_datos(web).motor

    @event.listens_for(engine, "connect")
    def app_role(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    yield web, admin
    engine.dispose()
    command.downgrade(cfg, "0001")
    admin.dispose()
