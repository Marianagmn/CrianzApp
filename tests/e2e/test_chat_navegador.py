"""Chat en Chromium: el texto del modelo nunca se interpreta como HTML y las fuentes se ven en tabla."""

import json

import pytest
from conftest import correr_axe, describir

MALICIOSO = '<img src=x onerror="window.__xss=1">Hola <b>negrita</b>'


@pytest.fixture
def pagina(navegador, servidor):
    pagina = navegador.new_page()
    pagina.respuesta = (
        200,
        {
            "answer": f"{MALICIOSO}\n\nQué puedes intentar:\n• Respira con calma [Fuente 1].",
            "mode": "agent",
            "notice": None,
            "sources": [{"fuente": 1, "origen": "base", "documento": "Guía TBRI", "pagina": 12}],
            "recommendations": [
                {"slug": "agua-comida-y-calma", "titulo": "Agua, comida y calma", "minutos": 12},
                {"slug": "javascript:alert(1)", "titulo": "malicioso", "minutos": 1},
            ],
        },
    )
    pagina.enviados = []

    def api(route):
        if route.request.method == "POST":
            pagina.enviados.append(json.loads(route.request.post_data))
        estado, cuerpo = pagina.respuesta if route.request.method == "POST" else (204, None)
        route.fulfill(status=estado, content_type="application/json", body=json.dumps(cuerpo) if cuerpo else "")

    pagina.route("**/api/v1/assistant/**", api)
    pagina.goto(servidor + "/_asistente")
    yield pagina
    pagina.close()


def test_enter_envia_y_el_html_del_modelo_se_muestra_como_texto(pagina):
    pagina.fill("#campo-mensaje", "¿Cómo manejo una rabieta?")
    pagina.press("#campo-mensaje", "Enter")
    pagina.wait_for_selector(".chat__mensaje--asistente")

    assert pagina.enviados == [{"message": "¿Cómo manejo una rabieta?"}]  # sin historial desde el navegador
    assert pagina.evaluate("window.__xss") is None
    assert pagina.locator(".chat__mensaje--asistente img, .chat__mensaje--asistente b").count() == 0
    assert "<b>negrita</b>" in pagina.locator(".chat__mensaje--asistente").inner_text()
    assert pagina.locator(".chat__fuentes tbody tr").inner_text().split("\t") == ["[Fuente 1]", "Guía TBRI, p. 12"]
    assert pagina.input_value("#campo-mensaje") == ""
    enlaces = pagina.locator(".chat__recomendaciones a")
    assert enlaces.count() == 1  # el slug inválido se descarta
    assert enlaces.get_attribute("href") == "/biblioteca/modulo/agua-comida-y-calma"


def test_error_del_servidor_conserva_la_pregunta_y_la_explica(pagina):
    pagina.respuesta = (429, {"error": {"code": "rate_limited"}})

    pagina.fill("#campo-mensaje", "pregunta")
    pagina.click("[data-enviar]")
    pagina.wait_for_selector("#error-mensaje:not([hidden])")

    assert "Espera unos minutos" in pagina.inner_text("#error-mensaje")
    assert pagina.input_value("#campo-mensaje") == "pregunta"
    assert pagina.locator(".chat__mensaje").count() == 0


def test_mensaje_vacio_no_llama_a_la_api(pagina):
    pagina.click("[data-enviar]")

    assert not pagina.locator("#error-mensaje").is_hidden()
    assert pagina.enviados == []


def test_con_una_respuesta_pintada_sigue_sin_violaciones_axe(pagina):
    pagina.fill("#campo-mensaje", "hola")
    pagina.press("#campo-mensaje", "Enter")
    pagina.wait_for_selector(".chat__fuentes")

    violaciones = correr_axe(pagina)

    assert violaciones == [], describir(violaciones)
