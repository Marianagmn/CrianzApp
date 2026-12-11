"""Atomicidad, sesión y seguridad del simulador guionizado en PostgreSQL real."""

import re
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import event, text

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.simulador import cargar

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_identidad import PASSWORD, csrf, login
from .test_inscripcion import _cuidadora, operacion  # noqa: F401

ESCENARIO = cargar()[2][0].id
PRACTICA = "/practicar/" + ESCENARIO
API = f"/api/v1/simulador/{ESCENARIO}/turnos"


@pytest.fixture
def practica(operacion, variables):  # noqa: F811
    _, admin, servicio, operador = operacion
    app = create_app(cargar_configuracion(variables), simulador=True)
    motor = base_de_datos(app).motor

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    cliente, email, _, persona = _cuidadora(app, admin, servicio, operador)
    consentimiento(cliente, "service")
    yield app, admin, cliente, email, persona
    motor.dispose()


def _abrir(cliente):
    vista = cliente.get(PRACTICA)
    assert vista.status_code == 200
    return re.search(r'data-practica="([0-9a-f-]{36})"', vista.get_data(as_text=True)).group(1)


def _turno(cliente, practica, cuerpo="Qué día tan largo.", clave=None):
    return cliente.post(
        API,
        json={"respuesta": cuerpo},
        headers={"X-CSRFToken": csrf(cliente), "X-Practice-ID": practica, "Idempotency-Key": str(clave or uuid4())},
    )


def test_reintentos_concurrentes_turnos_y_cierre(practica):
    app, admin, cliente, _, _ = practica
    p = _abrir(cliente)
    clave = uuid4()

    def enviar(_):
        otra = app.test_client()
        otra._cookies = cliente._cookies.copy()
        respuesta = _turno(otra, p, clave=clave)
        assert respuesta.status_code == 200
        return respuesta.json

    with ThreadPoolExecutor(max_workers=6) as hilos:
        resultados = list(hilos.map(enviar, range(6)))
    assert [r["turno"] for r in resultados] == [1] * 6
    assert _turno(cliente, p, "otra", clave).status_code == 409
    for numero in range(2, 7):
        assert _turno(cliente, p).json["turno"] == numero
    assert _turno(cliente, p).status_code == 409
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM simulator_replay")).scalar_one() == 6
        assert conn.execute(text("SELECT cardinality(scores) FROM simulator_practice")).scalar_one() == 6


def test_sesion_escenario_caducidad_y_consentimiento(practica):
    app, admin, cliente, email, _ = practica
    p = _abrir(cliente)
    otro = app.test_client()
    assert login(otro, email).status_code == 200
    assert _turno(otro, p).status_code == 404
    assert _turno(cliente, p, "x" * 501).status_code == 400
    consentimiento(cliente, "service", False)
    assert _turno(cliente, p).status_code == 403
    consentimiento(cliente, "service")
    with admin.begin() as conn:
        conn.execute(text("UPDATE simulator_practice SET expires_at = clock_timestamp()"))
    assert _turno(cliente, p).status_code == 404
    nueva = _abrir(cliente)
    assert nueva != p and _turno(cliente, nueva).status_code == 200


def test_riesgo_termina_practica_emite_senal_y_no_guarda_texto(practica, caplog):
    _, admin, cliente, _, persona = practica
    p = _abrir(cliente)
    mensaje = "Pregunta sintética sobre autolesión."
    respuesta = _turno(cliente, p, mensaje)
    assert respuesta.status_code == 200 and respuesta.json["terminado"]
    assert respuesta.json["seguridad"] and not respuesta.json["reaccion"]
    assert _turno(cliente, p).status_code == 409
    with admin.connect() as conn:
        assert conn.execute(text("SELECT participant_id, category, source FROM safety_signal")).one() == (
            persona,
            "autolesion",
            "simulador",
        )
        assert mensaje not in conn.execute(text("SELECT response::text FROM simulator_replay")).scalar_one()
    assert mensaje not in caplog.text


@pytest.mark.e2e
def test_practica_real_en_chromium(practica):
    app, _, _, email, _ = practica
    with servido(app) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.goto(base + PRACTICA)
        assert correr_axe(pagina) == []
        pagina.locator('[name="respuesta"]').fill("Qué día tan largo.")
        pagina.locator('[data-formulario] button[type="submit"]').click()
        pagina.get_by_text("Turno 1 de 6.").wait_for()
