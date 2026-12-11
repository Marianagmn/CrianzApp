"""Caracterización multipaso en Chromium: pasos, «Atrás» sin perder respuestas y errores de la API."""

import json

import pytest
from playwright.sync_api import expect

API = "**/api/v1/me/onboarding"


@pytest.fixture
def pagina(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []

    def api(route):
        if route.request.method == "PUT":
            enviados.append(json.loads(route.request.post_data))
            route.fulfill(status=pagina.estado_put, content_type="application/json", body=pagina.cuerpo_put)
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"onboarding": pagina.previas}))

    pagina.estado_put, pagina.cuerpo_put, pagina.previas = 204, "", None
    pagina.enviados = enviados
    pagina.route(API, api)
    yield pagina
    pagina.close()


def _abrir(pagina, servidor):
    pagina.goto(servidor + "/_caracterizacion")
    pagina.wait_for_load_state("networkidle")


def _visibles(pagina):
    return pagina.locator("fieldset[data-paso]:visible").count()


def test_muestra_un_paso_a_la_vez_con_progreso(pagina, servidor):
    _abrir(pagina, servidor)

    assert _visibles(pagina) == 1
    assert pagina.locator("[data-progreso]").inner_text() == "Paso 1 de 4"
    assert not pagina.locator("[data-anterior]").is_visible()
    assert not pagina.locator("[data-guardar]").is_visible()


def test_no_avanza_sin_responder_y_lo_explica(pagina, servidor):
    _abrir(pagina, servidor)

    pagina.click("[data-siguiente]")

    assert pagina.locator("[data-progreso]").inner_text() == "Paso 1 de 4"
    assert "Prefiero no decirlo" in pagina.locator("fieldset:visible .campo__error").inner_text()


def test_atras_conserva_lo_respondido_y_guarda_con_la_version(pagina, servidor):
    _abrir(pagina, servidor)
    version = pagina.get_attribute("form[data-onboarding]", "data-version")

    pagina.check("input[name=rango_edad_cuidador][value=r25_34]")
    pagina.click("[data-siguiente]")
    pagina.click("[data-anterior]")
    assert pagina.is_checked("input[name=rango_edad_cuidador][value=r25_34]")
    pagina.click("[data-siguiente]")
    for campo, codigo in (("relacion", "abuela_abuelo"), ("nivel_educativo", "secundaria")):
        pagina.check(f"input[name={campo}][value={codigo}]")
        pagina.click("[data-siguiente]")
    pagina.check("input[name=rango_edad_nino][value=r3_4]")
    with pagina.expect_navigation():
        pagina.click("[data-guardar]")

    assert pagina.enviados == [
        {
            "version": version,
            "answers": {
                "rango_edad_cuidador": "r25_34",
                "relacion": "abuela_abuelo",
                "nivel_educativo": "secundaria",
                "rango_edad_nino": "r3_4",
            },
        }
    ]


def test_marca_las_respuestas_guardadas(pagina, servidor):
    pagina.previas = {"version": "x", "answers": {"rango_edad_cuidador": "r45_54"}}
    _abrir(pagina, servidor)

    expect(pagina.locator("input[name=rango_edad_cuidador][value=r45_54]")).to_be_checked()


def test_version_vieja_pide_recargar(pagina, servidor):
    pagina.estado_put, pagina.cuerpo_put = 409, json.dumps({"error": {"code": "onboarding_version"}})
    pagina.previas = {
        "version": "x",
        "answers": {
            "rango_edad_cuidador": "r18_24",
            "relacion": "madre",
            "nivel_educativo": "primaria",
            "rango_edad_nino": "r0_1",
        },
    }
    _abrir(pagina, servidor)
    for _ in range(3):
        pagina.click("[data-siguiente]")

    pagina.click("[data-guardar]")

    resumen = pagina.locator("[data-resumen-errores]")
    resumen.wait_for(state="visible")
    assert "Recarga la página" in resumen.inner_text()
    assert pagina.evaluate("document.activeElement.hasAttribute('data-resumen-errores')")
