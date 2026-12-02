"""Simulador en Chromium: reacción como texto, retroalimentación y salida por seguridad."""

import json

import pytest

TURNO = {
    "reaccion": "<b>Ya</b> me calmo",
    "estado": "calmandose",
    "lo_hiciste": ["Calma"],
    "prueba": ["Límite"],
    "evitar": [],
    "terminado": False,
    "seguridad": None,
    "turno": 1,
}


@pytest.fixture
def pagina(navegador, servidor):
    pagina = navegador.new_page()
    pagina.respuesta = TURNO
    pagina.route(
        "**/api/v1/simulador/**",
        lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(pagina.respuesta)),
    )
    pagina.goto(servidor + "/_practicar/correccion-golpe-hermano")
    yield pagina
    pagina.close()


def test_muestra_reaccion_como_texto_y_la_retroalimentacion(pagina):
    pagina.fill("#campo-respuesta", "Respiro y me acerco")
    pagina.click("[data-enviar]")
    pagina.wait_for_selector("text=Lo que hiciste bien")

    assert pagina.locator(".chat__mensaje--asistente b").count() == 0
    assert "<b>Ya</b> me calmo" in pagina.inner_text("[data-mensajes]")
    assert "Turno 1 de 6" in pagina.inner_text("[data-estado]")


def test_seguridad_detiene_la_practica(pagina):
    pagina.respuesta = {**TURNO, "reaccion": "", "terminado": True, "seguridad": "Llama a la Línea 106."}

    pagina.fill("#campo-respuesta", "algo")
    pagina.click("[data-enviar]")
    pagina.wait_for_selector("text=Salimos de la práctica")

    assert pagina.locator("[data-formulario]").is_hidden()
