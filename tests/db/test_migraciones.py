"""Alembic sobre una base vacía: subir, consultar, bajar y volver a subir."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, pool, text

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def alembic(url_postgres, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    configuracion = Config(str(RAIZ / "alembic.ini"))
    command.downgrade(configuracion, "base")  # empieza siempre desde una base vacía
    yield configuracion
    command.downgrade(configuracion, "base")


def _revision_aplicada(url):
    motor = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1), poolclass=pool.NullPool)
    with motor.connect() as conexion:
        if not inspect(conexion).has_table("alembic_version"):
            return None
        return conexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()


def test_hay_una_sola_cabeza_y_es_la_linea_base(alembic):
    assert ScriptDirectory.from_config(alembic).get_heads() == ["0001"]


def test_upgrade_head_desde_base_vacia(alembic, url_postgres):
    assert _revision_aplicada(url_postgres) is None

    command.upgrade(alembic, "head")

    assert _revision_aplicada(url_postgres) == "0001"


def test_la_linea_base_no_crea_tablas_de_negocio(alembic, url_postgres):
    command.upgrade(alembic, "head")
    motor = create_engine(url_postgres.replace("postgresql://", "postgresql+psycopg://", 1), poolclass=pool.NullPool)
    with motor.connect() as conexion:
        assert set(inspect(conexion).get_table_names()) == {"alembic_version"}


def test_downgrade_y_upgrade_son_reversibles(alembic, url_postgres):
    command.upgrade(alembic, "head")
    command.downgrade(alembic, "base")
    assert _revision_aplicada(url_postgres) is None

    command.upgrade(alembic, "head")
    assert _revision_aplicada(url_postgres) == "0001"


def test_sql_sin_conexion(alembic, capsys):
    command.upgrade(alembic, "head", sql=True)

    assert "alembic_version" in capsys.readouterr().out
