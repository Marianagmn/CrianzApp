"""Opt-in, cancelación y medición del booster sintético con el rol web."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, text

from crianzapp import create_app
from crianzapp.config import cargar_configuracion, resolver_zona
from crianzapp.infrastructure.booster import ClaveBooster, EnlacesBooster, WhatsAppSimulado
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.booster import generar_simulacion, programar
from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido

from .test_autorizacion import consentimiento
from .test_biblioteca import SLUG
from .test_inscripcion import _cuidadora, operacion  # noqa: F401


@pytest.fixture
def booster(operacion, variables):  # noqa: F811
    _, admin, servicio, operador = operacion
    enlaces = EnlacesBooster("demo", {"demo": ClaveBooster(b"a" * 32)})
    app = create_app(cargar_configuracion(variables), booster_enlaces=enlaces)
    motor = base_de_datos(app).motor

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    cliente, _, cuenta, _ = _cuidadora(app, admin, servicio, operador)
    consentimiento(cliente, "service")
    sembrar_contenido(admin)
    yield app, admin, cliente, cuenta, enlaces
    motor.dispose()


def test_opt_in_y_cancelacion_al_retirar_el_canal(booster):
    _, admin, cliente, cuenta, enlaces = booster
    canal = WhatsAppSimulado()
    with admin.begin() as conn:
        assert programar(conn, cuenta, SLUG) is None
    consentimiento(cliente, "whatsapp")
    with admin.begin() as conn:
        envio = programar(conn, cuenta, SLUG)
    assert envio is not None
    consentimiento(cliente, "whatsapp", False)
    with admin.begin() as conn:
        assert not generar_simulacion(conn, envio, enlaces, canal)
        assert conn.execute(text("SELECT cancelled_at FROM booster_delivery")).scalar_one() is not None
    assert canal.mensajes == []


def test_enlace_real_cuenta_solo_un_clic_concurrente_y_quita_el_referer(booster):
    app, admin, cliente, cuenta, enlaces = booster
    consentimiento(cliente, "whatsapp")
    canal = WhatsAppSimulado()
    with admin.begin() as conn:
        envio = programar(conn, cuenta, SLUG)
        assert generar_simulacion(conn, envio, enlaces, canal)
        assert not generar_simulacion(conn, envio, enlaces, canal)
    ruta = canal.mensajes[0].split()[-1]
    assert str(cuenta) not in ruta and "@" not in canal.mensajes[0]

    def abrir(_):
        return app.test_client().get(ruta)

    with ThreadPoolExecutor(max_workers=5) as hilos:
        assert all(
            r.status_code == 303
            and r.headers["Referrer-Policy"] == "no-referrer"
            and r.headers["Cache-Control"] == "no-store"
            and ruta not in r.headers["Location"]
            for r in hilos.map(abrir, range(5))
        )
    invalido = app.test_client().get(ruta + "a")
    assert invalido.status_code == 410 and invalido.headers["Referrer-Policy"] == "no-referrer"
    assert enlaces.verificar(enlaces.firmar(envio, SLUG, int(time.time()) + 60)).modulo_slug == SLUG
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM booster_click")).scalar_one() == 1


def test_agenda_local_se_guarda_como_instante_y_no_se_envia_antes(booster):
    _, admin, cliente, cuenta, enlaces = booster
    consentimiento(cliente, "whatsapp")
    canal = WhatsAppSimulado()
    zona = resolver_zona("America/Bogota")
    fecha = (datetime.now(UTC) + timedelta(hours=2)).astimezone(zona).replace(tzinfo=None)
    with admin.begin() as conn:
        envio = programar(conn, cuenta, SLUG, fecha, zona)
        assert envio is not None
        programado = conn.execute(text("SELECT scheduled_at FROM booster_delivery")).scalar_one()
        assert programado == fecha.replace(tzinfo=zona).astimezone(UTC)
        assert not generar_simulacion(conn, envio, enlaces, canal)
    assert canal.mensajes == []
