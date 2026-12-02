"""Check-ins de 1 clic en Chromium: una clave de idempotencia estable por check-in (T-ACTIVITY)."""

import json

import pytest


@pytest.fixture
def pagina(navegador, servidor):
    pagina = navegador.new_page()
    pagina.enviados = []
    pagina.estados = []

    def api(route):
        pagina.enviados.append((route.request.headers.get("idempotency-key"), json.loads(route.request.post_data)))
        estado = pagina.estados.pop(0) if pagina.estados else 201
        route.fulfill(status=estado, content_type="application/json", body="{}")

    pagina.route("**/api/v1/checkins", api)
    pagina.goto(servidor + "/_checkin")
    yield pagina
    pagina.close()


def test_un_clic_envia_el_valor_y_lo_confirma(pagina):
    pagina.click("#titulo-checkin-inicio_sesion ~ .checkin__opciones [data-valor='4']")
    pagina.wait_for_selector("text=Quedó guardado")

    clave, cuerpo = pagina.enviados[0]
    assert cuerpo == {"tipo": "estres", "momento": "inicio_sesion", "valor": 4}
    assert clave and len(clave) >= 16


def test_un_reintento_usa_la_misma_clave(pagina):
    pagina.estados = [500]
    boton = "#titulo-checkin-inicio_sesion ~ .checkin__opciones [data-valor='2']"

    pagina.click(boton)
    pagina.wait_for_selector("text=No se pudo guardar")
    pagina.click(boton)
    pagina.wait_for_selector("text=Quedó guardado")

    assert len(pagina.enviados) == 2 and pagina.enviados[0][0] == pagina.enviados[1][0]


def test_micro_consulta_del_modulo_lleva_el_comentario(pagina):
    pagina.fill("[data-comentario]", "Me ayudó lo del agua")
    pagina.click("#titulo-checkin-modulo ~ .checkin__opciones [data-valor='3']")
    pagina.wait_for_selector("section[data-tipo='modulo'] >> text=Quedó guardado")

    _, cuerpo = pagina.enviados[0]
    assert cuerpo == {
        "tipo": "modulo",
        "momento": "fin_modulo",
        "valor": 3,
        "modulo": "agua-comida-y-calma",
        "comentario": "Me ayudó lo del agua",
    }


def test_ya_respondido_hoy_se_explica(pagina):
    pagina.estados = [409]

    pagina.click("#titulo-practica ~ .checkin__opciones [data-valor='1']")

    pagina.wait_for_selector("text=Ya respondiste esta pregunta por hoy")
