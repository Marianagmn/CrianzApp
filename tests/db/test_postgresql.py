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


def test_comprobacion_y_ready_con_la_base_disponible(app):
    assert base_de_datos(app).comprobar() is True
    assert app.test_client().get("/health/ready").get_json() == {"estado": "listo"}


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
