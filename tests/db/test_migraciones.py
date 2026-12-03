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
CABEZA = "0022"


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


def test_upgrade_desde_main_0002a_preserva_consentimientos(alembic, url_postgres):
    """main tras #36/#38 está en 0002a: la integración S4–S16 sube desde ahí sin perder datos."""
    command.upgrade(alembic, "0002a")
    with _motor(url_postgres).begin() as conexion:
        versiones = conexion.execute(text("SELECT count(*) FROM consent_version")).scalar_one()

    command.upgrade(alembic, "head")

    assert _revision_aplicada(url_postgres) == CABEZA
    with _motor(url_postgres).connect() as conexion:
        assert conexion.execute(text("SELECT count(*) FROM consent_version")).scalar_one() == versiones


def test_upgrade_desde_0004_de_s4_llega_a_la_cabeza(alembic, url_postgres):
    """0004 es la cabeza de #37; 0005–0007 son de Mariana (#39, #40, #41)."""
    command.upgrade(alembic, "0004")
    command.upgrade(alembic, "head")

    assert _revision_aplicada(url_postgres) == CABEZA
    with _motor(url_postgres).connect() as conexion:
        tablas = set(inspect(conexion).get_table_names())
    assert {"program_cohort", "program_session", "content_item", "content_version"} <= tablas
    assert {"content_completion", "assistant_turn"} <= tablas


# Privilegios exactos de crianzapp_app en la cabeza (docs/seguridad/permisos-bd.md).
# Una tabla nueva sin entrada aquí hace fallar la prueba: sus permisos se revisan a propósito.
PRIVILEGIOS_APP = {
    "support_request": {"SELECT", "INSERT"},
    "privacy_request": {"SELECT"},
    "wall_post": {"SELECT", "INSERT"},
    "wall_reaction": {"SELECT", "INSERT"},
    "wall_report": {"SELECT", "INSERT"},
    "wall_block": {"SELECT", "INSERT"},
    "wall_question": {"SELECT", "INSERT"},
    "booster_click": set(),
    "booster_delivery": set(),
    "gym_attempt": {"SELECT", "INSERT"},
    "gym_challenge": {"SELECT", "INSERT"},
    "gym_badge": {"SELECT", "INSERT"},
    "simulator_practice": {"SELECT", "INSERT", "DELETE"},
    "simulator_replay": {"SELECT", "INSERT"},
    "instrument_version": {"SELECT"},
    "instrument_schedule": {"SELECT"},
    "instrument_response": {"SELECT", "INSERT"},
    "research_export": {"SELECT", "INSERT"},
    "safety_signal": {"SELECT", "INSERT"},
    "dashboard_admin_scope": {"SELECT"},
    "dashboard_release": {"SELECT", "INSERT"},
    "study_attendance": {"SELECT", "INSERT"},
    "checkin_offer": {"SELECT", "INSERT"},
    "checkin_response": {"SELECT", "INSERT"},
    "study_activity": {"SELECT", "INSERT"},
    "alembic_version": {"SELECT"},
    "assistant_turn": {"INSERT"},
    "audit_event": {"INSERT"},
    "consent_record": {"SELECT", "INSERT"},
    "consent_version": {"SELECT"},
    "content_asset": {"SELECT", "INSERT"},  # metadatos de subidas; sin UPDATE ni DELETE (0009)
    "content_completion": {"SELECT", "INSERT"},
    "content_item": {"SELECT", "INSERT"},
    "content_transition": {"SELECT", "INSERT"},  # historial editorial, solo inserción (0009)
    "content_version": {"SELECT", "INSERT"},  # UPDATE solo por columna; el disparador hace cumplir el flujo
    "identity_account": {"SELECT", "INSERT"},
    "identity_invitation": {"SELECT", "DELETE"},
    "identity_session": {"SELECT", "INSERT", "DELETE"},
    "identity_study_link": set(),
    "identity_throttle": {"SELECT", "INSERT", "DELETE"},
    "identity_token": {"SELECT", "INSERT", "DELETE"},
    "program_cohort": {"SELECT"},
    "program_session": {"SELECT"},
    "role_grant": {"SELECT"},
    "study_onboarding": {"SELECT", "INSERT"},
    "study_membership": set(),  # historial de pertenencia: solo el operador, vía funciones (0008)
    "study_participant": {"SELECT"},
}
# UPDATE solo por columna, nunca sobre la tabla completa.
UPDATE_POR_COLUMNA = {
    "support_request": {"assigned_to", "assigned_at", "closed_at"},
    "wall_post": {"status"},
    "simulator_practice": {"state", "turn_count", "finished", "scores", "expires_at"},
    "research_export": {"revoked_at"},
    "safety_signal": {"assigned_to", "assigned_at", "acknowledged_at", "closed_at"},
    "study_attendance": {"attended", "marked_by", "marked_at"},
    "content_version": {
        "blocks",
        "description",
        "minutes",
        "published_at",
        "review_note",
        "status",
        "title",
        "updated_at",
    },
    "identity_account": {"password_changed_at", "password_hash", "verified_at"},
    "identity_session": {"last_used"},
    "identity_throttle": {"attempts", "blocked_until", "expires_at"},
    "identity_token": {"digest", "expires_at"},
    "study_onboarding": {"answers", "schema_version", "updated_at"},
}
# Funciones SECURITY DEFINER que la app puede ejecutar; el resto, no.
FUNCIONES_APP = {
    "support_facilitator_permitted(uuid,uuid,uuid)",
    "study_own_participant(uuid)",
    "study_facilitator_consent(uuid,uuid,boolean)",
    "dashboard_aggregate_role(uuid,uuid)",
    "booster_record_click(uuid,boolean)",
    "wall_service_active(uuid,uuid,boolean)",
    "dashboard_members(uuid,uuid,boolean)",
    "dashboard_turns(uuid,uuid,boolean)",
}
TODOS = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")


def test_la_app_tiene_exactamente_los_privilegios_previstos(alembic, url_postgres, rol_app):
    command.upgrade(alembic, "head")

    with _motor(url_postgres).connect() as conexion:
        tablas = conexion.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars()
        reales = {
            t: {
                p
                for p in TODOS
                if conexion.execute(
                    text("SELECT has_table_privilege(:r, :t, :p)"), {"r": rol_app, "t": f"public.{t}", "p": p}
                ).scalar()
            }
            for t in tablas
        }
        columnas = conexion.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.column_privileges "
                "WHERE grantee = :r AND table_schema = 'public' AND privilege_type = 'UPDATE'"
            ),
            {"r": rol_app},
        ).all()
        funciones = {
            f
            for f, ejecuta in conexion.execute(
                text(
                    "SELECT p.oid::regprocedure::text, has_function_privilege(:r, p.oid, 'EXECUTE') "
                    "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public'"
                ),
                {"r": rol_app},
            )
            if ejecuta
        }

    assert reales == PRIVILEGIOS_APP
    update: dict[str, set[str]] = {}
    for tabla, columna in columnas:
        update.setdefault(tabla, set()).add(columna)
    assert update == UPDATE_POR_COLUMNA
    assert funciones == FUNCIONES_APP


@pytest.mark.parametrize("origen", ["0007", "0008", "0012", "0017", "0021"])
def test_actualizacion_desde_cortes_de_integracion(alembic, url_postgres, origen):
    command.upgrade(alembic, origen)
    assert _revision_aplicada(url_postgres) == origen
    command.upgrade(alembic, "head")
    assert _revision_aplicada(url_postgres) == CABEZA
