"""Conexión, sesión por petición y rollback contra PostgreSQL 16 real."""

import pytest
from sqlalchemy import text

from crianzapp.infrastructure.db import base_de_datos, sesion


def test_conecta_a_postgresql_16(app):
    with base_de_datos(app).motor.connect() as conexion:
        version = conexion.execute(text("SHOW server_version_num")).scalar_one()

    assert int(version) // 10000 == 16


def test_la_conexion_tiene_tiempo_maximo_por_consulta(app):
    with base_de_datos(app).motor.connect() as conexion:
        assert conexion.execute(text("SHOW statement_timeout")).scalar_one() == "15s"


def test_ready_exige_la_base_y_el_esquema_migrado(app, url_postgres, monkeypatch):
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    alembic = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    command.downgrade(alembic, "base")
    cliente = app.test_client()

    assert base_de_datos(app).comprobar() is True  # hay base…
    assert cliente.get("/health/ready").status_code == 503  # …pero sin migrar: no está lista

    command.upgrade(alembic, "head")
    assert cliente.get("/health/ready").get_json() == {"estado": "listo"}
    command.downgrade(alembic, "base")


def test_una_sesion_por_peticion_que_se_cierra_al_terminar(app):
    with app.test_request_context():
        primera = sesion()
        assert sesion() is primera  # la misma durante toda la petición
        assert primera.execute(text("SELECT 1")).scalar_one() == 1
    with app.test_request_context():
        assert sesion() is not primera  # otra petición, otra sesión


def test_si_la_peticion_falla_no_se_guarda_nada(app, tabla_de_prueba):
    with pytest.raises(RuntimeError), app.test_request_context():
        sesion().execute(text(f"INSERT INTO {tabla_de_prueba} VALUES ('a medias')"))  # noqa: S608
        raise RuntimeError("falla en mitad de la petición")

    with app.test_request_context():
        assert sesion().execute(text(f"SELECT count(*) FROM {tabla_de_prueba}")).scalar_one() == 0  # noqa: S608


def test_lo_confirmado_se_guarda(app, tabla_de_prueba):
    with app.test_request_context():
        sesion().execute(text(f"INSERT INTO {tabla_de_prueba} VALUES ('confirmado')"))  # noqa: S608
        sesion().commit()

    with app.test_request_context():
        assert sesion().execute(text(f"SELECT count(*) FROM {tabla_de_prueba}")).scalar_one() == 1  # noqa: S608


def test_sin_commit_se_descarta_al_cerrar(app, tabla_de_prueba):
    with app.test_request_context():
        sesion().execute(text(f"INSERT INTO {tabla_de_prueba} VALUES ('olvidado')"))  # noqa: S608

    with app.test_request_context():
        assert sesion().execute(text(f"SELECT count(*) FROM {tabla_de_prueba}")).scalar_one() == 0  # noqa: S608


def test_el_motor_no_muestra_la_contrasena(app, url_postgres):
    contrasena = base_de_datos(app).motor.url.password

    assert contrasena
    assert contrasena not in repr(base_de_datos(app).motor)
    assert contrasena not in str(base_de_datos(app).motor.url)


def test_los_errores_de_conexion_no_muestran_la_contrasena(url_postgres, monkeypatch):
    """Ni psycopg, ni SQLAlchemy, ni Alembic repiten la contraseña en sus errores (valor sintético)."""
    import secrets
    from pathlib import Path
    from urllib.parse import urlsplit, urlunsplit

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, pool
    from sqlalchemy.exc import OperationalError

    secreto = "sintetica-" + secrets.token_hex(8)
    partes = urlsplit(url_postgres)
    url_mala = urlunsplit(partes._replace(netloc=f"{partes.username}:{secreto}@{partes.hostname}:{partes.port}"))

    with pytest.raises(OperationalError) as error_motor:
        create_engine(url_mala, poolclass=pool.NullPool).connect()
    monkeypatch.setenv("DATABASE_URL", url_mala)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    with pytest.raises(OperationalError) as error_alembic:
        command.upgrade(Config(str(Path(__file__).resolve().parents[2] / "alembic.ini")), "head")

    for error in (error_motor, error_alembic):
        texto = str(error.value) + repr(error.value)
        assert "password authentication failed" in texto  # el error es útil…
        assert secreto not in texto  # …y no lleva la contraseña
