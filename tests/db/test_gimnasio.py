"""Progreso individual, corrección y premios bajo concurrencia (S12)."""

import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from crianzapp.domain.gimnasio.banco import cargar
from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_identidad import PASSWORD, csrf
from .test_inscripcion import _cuidadora, operacion  # noqa: F401

API = "/api/v1/gimnasio/respuestas"


@pytest.fixture
def cuidador(operacion):  # noqa: F811
    web, admin, servicio, operador = operacion
    cliente, email, _, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(cliente, "service")
    return web, admin, cliente, email, participante


def _reto(cliente):
    pagina = cliente.get("/gimnasio")
    assert pagina.status_code == 200
    return cargar().item(re.search(r'data-item="([^"]+)"', pagina.get_data(as_text=True)).group(1))


def _responder(cliente, item, respuesta):
    return cliente.post(API, json={"item": item, "respuesta": respuesta}, headers={"X-CSRFToken": csrf(cliente)})


def test_reto_sin_respuesta_precargada_y_progreso_privado(cuidador):
    web, admin, cliente, _, persona = cuidador
    reto = _reto(cliente)
    assert reto.explicacion.encode() not in cliente.get("/gimnasio").data
    assert _responder(cliente, "otro-item", reto.correcta).status_code == 409
    assert _responder(cliente, reto.id, {"puntaje": 999}).status_code == 400
    respuesta = _responder(cliente, reto.id, reto.correcta)
    assert respuesta.json["correcta"] and respuesta.json["insignias_nuevas"] == ["Primer paso"]
    assert _responder(cliente, reto.id, reto.correcta).json["insignias_nuevas"] == []
    assert b"Ya registraste el reto de hoy." in cliente.get("/gimnasio").data
    assert b"Obtenida" in cliente.get("/gimnasio/progreso").data
    assert web.test_client().get("/gimnasio/progreso").status_code == 401
    consentimiento(cliente, "service", False)
    assert cliente.get("/gimnasio/progreso").status_code == 403
    with admin.connect() as conn:
        assert conn.execute(text("SELECT participant_id FROM gym_badge")).scalar_one() == persona


def test_una_insignia_y_un_intento_entre_pestanas_concurrentes(cuidador):
    web, admin, cliente, _, _ = cuidador
    reto = _reto(cliente)

    def enviar(_):
        otra = web.test_client()
        otra._cookies = cliente._cookies.copy()
        respuesta = _responder(otra, reto.id, reto.correcta)
        assert respuesta.status_code == 200
        return respuesta.json["insignias_nuevas"]

    with ThreadPoolExecutor(max_workers=6) as hilos:
        resultados = list(hilos.map(enviar, range(6)))
    assert sum(len(nuevas) for nuevas in resultados) == 1
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM gym_attempt")).scalar_one() == 1
        assert conn.execute(text("SELECT count(*) FROM gym_badge")).scalar_one() == 1


@pytest.mark.e2e
def test_reto_real_y_vista_de_progreso_con_axe(cuidador):
    web, admin, cliente, email, _ = cuidador
    sembrar_contenido(admin)
    reto = _reto(cliente)
    valor = str(reto.correcta).lower() if isinstance(reto.correcta, bool) else reto.correcta
    with servido(web) as (base, navegador):
        pagina = ingresar(navegador, base, email, PASSWORD)
        pagina.get_by_role("link", name="Reto del día").click()
        assert correr_axe(pagina) == []
        pagina.locator(f'[data-respuesta="{valor}"]').click()
        pagina.get_by_text("¡Bien visto!").wait_for()
        pagina.get_by_role("link", name="Ver mi progreso").click()
        pagina.get_by_text("Obtenida", exact=True).wait_for()
        assert correr_axe(pagina) == []
