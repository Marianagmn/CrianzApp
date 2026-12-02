"""Muro sin su API (S13): la pantalla es de solo lectura y no ofrece acciones que fallarían."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import event

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import base_de_datos, crear_motor
from crianzapp.sinteticos.muro import MuroSintetico

from .test_autorizacion import consentimiento
from .test_identidad import login, registrar

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def muro_app(url_postgres, variables, rol_app, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_ENTORNO", "pruebas")
    admin = crear_motor(url_postgres)
    cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    web = create_app(cargar_configuracion(variables), esquema=None, catalogo_programa=None, muro=MuroSintetico())
    motor = base_de_datos(web).motor

    @event.listens_for(motor, "connect")
    def app_role(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    yield web, admin
    motor.dispose()
    command.downgrade(cfg, "0001")
    admin.dispose()


def test_sin_api_del_muro_la_pantalla_es_de_solo_lectura(muro_app):
    web, admin = muro_app
    assert not any(endpoint.startswith("muro_api.") for endpoint in web.view_functions)
    client, email, _datos, _token = registrar(web, admin)
    assert login(client, email).status_code == 200
    consentimiento(client, "service")

    html = client.get("/muro").get_data(as_text=True)

    assert "Solo lectura" in html
    assert "<form" not in html and "data-muro-publicar" not in html
    assert "data-reaccion" not in html and "data-reportar" not in html
    assert "/api/v1/muro/" not in html
