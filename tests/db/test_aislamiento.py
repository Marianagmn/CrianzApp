"""La configuración de pruebas incorrecta se rechaza antes de cualquier operación destructiva."""

import pytest
from sqlalchemy import create_engine, pool, text

from .desechable import (
    PREFIJO,
    BaseNoDesechable,
    asegurar_desechable,
    borrar_base_desechable,
    validar_servidor_de_pruebas,
)

LOCAL = "postgresql://prueba:sintetica@127.0.0.1:5432/crianzapp_pruebas"


# --- Sin PostgreSQL: se rechaza antes de conectarse ---------------------------


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://prueba:sintetica@db.staging.example:5432/crianzapp_pruebas",
        "postgresql://prueba:sintetica@10.0.0.5:5432/crianzapp_pruebas",
        "postgresql://prueba:sintetica@crianzapp-prueba.example:5432/crianzapp_pruebas",
    ],
)
def test_un_servidor_remoto_se_rechaza_aunque_la_base_se_llame_de_pruebas(url):
    with pytest.raises(BaseNoDesechable, match="debe ser local"):
        validar_servidor_de_pruebas(url, {})


@pytest.mark.parametrize("entorno", ["staging", "produccion"])
def test_no_se_corre_con_un_entorno_real_activo(entorno):
    with pytest.raises(BaseNoDesechable, match="staging o produccion"):
        validar_servidor_de_pruebas(LOCAL, {"CRIANZAPP_ENTORNO": entorno})


def test_no_se_reutilizan_las_credenciales_de_la_aplicacion():
    with pytest.raises(BaseNoDesechable, match="misma DATABASE_URL"):
        validar_servidor_de_pruebas(LOCAL, {"DATABASE_URL": LOCAL})


def test_solo_postgresql():
    with pytest.raises(BaseNoDesechable, match="postgresql"):
        validar_servidor_de_pruebas("sqlite:///crianzapp_pruebas.db", {})


def test_el_mensaje_no_muestra_la_contrasena():
    with pytest.raises(BaseNoDesechable) as error:
        validar_servidor_de_pruebas("postgresql://prueba:sintetica@remoto.example/x", {})

    assert "sintetica" not in str(error.value)


def test_no_se_borra_una_base_sin_el_prefijo_de_pruebas():
    with pytest.raises(BaseNoDesechable, match="no se borra"):
        borrar_base_desechable(LOCAL, "crianzapp")


# --- Con PostgreSQL: la base misma confirma que es desechable ----------------


def test_la_base_de_la_ejecucion_esta_marcada_como_desechable(url_postgres):
    with create_engine(url_postgres, poolclass=pool.NullPool).connect() as conexion:
        asegurar_desechable(conexion)  # no lanza


def test_la_base_del_servidor_no_es_desechable(servidor_postgres):
    """La base de mantenimiento del servidor (sin la marca) nunca recibe operaciones destructivas."""
    with create_engine(servidor_postgres, poolclass=pool.NullPool).connect() as conexion:
        with pytest.raises(BaseNoDesechable, match="no es una base desechable"):
            asegurar_desechable(conexion)


def test_una_base_con_el_prefijo_pero_sin_marca_no_se_borra(servidor_postgres):
    nombre = PREFIJO + "sin_marca"
    motor = create_engine(servidor_postgres, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        conexion.execute(text(f'DROP DATABASE IF EXISTS "{nombre}"'))
        conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
    try:
        with pytest.raises(BaseNoDesechable, match="no tiene la marca"):
            borrar_base_desechable(servidor_postgres, nombre)
        with motor.connect() as conexion:
            assert conexion.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": nombre}).scalar()
    finally:
        with motor.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE "{nombre}"'))
