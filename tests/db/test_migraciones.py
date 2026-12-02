"""Alembic sobre una base desechable: subir, bajar, bloqueo entre procesos, fallos y permisos."""

import shutil
import time
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, pool, text

from .desechable import asegurar_desechable

RAIZ = Path(__file__).resolve().parents[2]
BLOQUEO = 7_260_219_001
CABEZA = "0007"


def _motor(url):
    return create_engine(url, poolclass=pool.NullPool)


@pytest.fixture
def alembic(url_postgres, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    with _motor(url_postgres).connect() as conexion:
        asegurar_desechable(conexion)  # antes de bajar la base, confirmar que es la desechable
    configuracion = Config(str(RAIZ / "alembic.ini"))
    command.downgrade(configuracion, "base")
    yield configuracion
    command.downgrade(configuracion, "base")


def _revision_aplicada(url):
    with _motor(url).connect() as conexion:
        if not inspect(conexion).has_table("alembic_version"):
            return None
        return conexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()


def test_hay_una_sola_cabeza(alembic):
    assert ScriptDirectory.from_config(alembic).get_heads() == [CABEZA]


def test_upgrade_head_desde_base_vacia(alembic, url_postgres):
    assert _revision_aplicada(url_postgres) is None

    command.upgrade(alembic, "head")

    assert _revision_aplicada(url_postgres) == CABEZA


def test_la_linea_base_no_crea_tablas_de_negocio(alembic, url_postgres):
    command.upgrade(alembic, "0001")
    with _motor(url_postgres).connect() as conexion:
        assert set(inspect(conexion).get_table_names()) == {"alembic_version"}


def test_downgrade_y_upgrade_son_reversibles(alembic, url_postgres):
    command.upgrade(alembic, "head")
    command.downgrade(alembic, "base")
    assert _revision_aplicada(url_postgres) is None

    command.upgrade(alembic, "head")
    assert _revision_aplicada(url_postgres) == CABEZA


def test_sql_sin_conexion(alembic, capsys):
    command.upgrade(alembic, "head", sql=True)

    assert "alembic_version" in capsys.readouterr().out


# --- Bloqueo entre procesos y fallos ------------------------------------------


def test_si_otro_proceso_migra_se_espera_un_tiempo_acotado(alembic, url_postgres, monkeypatch):
    monkeypatch.setenv("CRIANZAPP_MIGRACIONES_ESPERA_S", "2")
    otro = _motor(url_postgres).connect()
    otro.execute(text("SELECT pg_advisory_lock(:id)"), {"id": BLOQUEO})
    try:
        inicio = time.monotonic()
        with pytest.raises(RuntimeError, match="Otra migración sigue en curso"):
            command.upgrade(alembic, "head")
        assert time.monotonic() - inicio < 10  # no espera indefinidamente
    finally:
        otro.close()
    command.upgrade(alembic, "head")  # liberado el bloqueo, migra normalmente
    assert _revision_aplicada(url_postgres) == CABEZA


@pytest.fixture
def versiones_con_una_migracion_rota(tmp_path):
    """Copia de las migraciones más una 0002 que falla a la mitad."""
    shutil.copy(RAIZ / "migrations" / "versions" / "0001_linea_base.py", tmp_path)
    (tmp_path / "0002_rota.py").write_text(
        'revision = "0002"\ndown_revision = "0001"\nbranch_labels = None\ndepends_on = None\n'
        "from alembic import op\n\n"
        "def upgrade():\n"
        '    op.execute("CREATE TABLE prueba_a_medias (x int)")\n'
        '    raise RuntimeError("fallo original de la migración")\n\n'
        "def downgrade():\n    pass\n",
        encoding="utf-8",
    )
    return tmp_path


def test_una_migracion_que_falla_hace_rollback_y_libera_el_bloqueo(
    alembic, url_postgres, versiones_con_una_migracion_rota
):
    command.upgrade(alembic, "0001")
    alembic.set_main_option("version_locations", str(versiones_con_una_migracion_rota))

    with pytest.raises(RuntimeError, match="fallo original de la migración"):  # el error original no se tapa
        command.upgrade(alembic, "head")

    with _motor(url_postgres).connect() as conexion:
        assert conexion.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": BLOQUEO}).scalar_one()  # libre
        assert not inspect(conexion).has_table("prueba_a_medias")  # rollback
    assert _revision_aplicada(url_postgres) == "0001"


# --- Permisos del rol de la aplicación --------------------------------------


def test_la_app_solo_puede_leer_la_version_del_esquema(alembic, url_postgres, rol_app):
    command.upgrade(alembic, "head")

    with _motor(url_postgres).connect() as conexion:
        permisos = {
            p
            for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")
            if conexion.execute(
                text("SELECT has_table_privilege(:r, 'alembic_version', :p)"), {"r": rol_app, "p": p}
            ).scalar()
        }

    assert permisos == {"SELECT"}


def test_upgrade_desde_s2_preserva_la_linea_de_migracion(alembic, url_postgres):
    command.upgrade(alembic, "0001")
    assert _revision_aplicada(url_postgres) == "0001"
    command.upgrade(alembic, "head")
    assert _revision_aplicada(url_postgres) == CABEZA
    command.downgrade(alembic, "0002")
    assert _revision_aplicada(url_postgres) == "0002"


def test_desde_0003_publicada_preserva_catalogo_y_cierra_ramas(alembic, url_postgres):
    command.upgrade(alembic, "0003")
    assert _revision_aplicada(url_postgres) == "0003"
    command.upgrade(alembic, "head")
    assert _revision_aplicada(url_postgres) == CABEZA
    with _motor(url_postgres).connect() as conexion:
        assert conexion.execute(text("SELECT count(*) FROM consent_version WHERE evidence_legacy")).scalar_one() == 4
