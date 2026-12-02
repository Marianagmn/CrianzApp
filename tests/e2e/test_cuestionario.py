"""Cuestionario en Chromium: exige todas las respuestas y envía enteros con la versión."""

import json


def test_sin_responder_todo_muestra_faltantes_y_no_envia(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []
    pagina.route("**/api/v1/instrumentos/**", lambda r: (enviados.append(r.request.post_data), r.fulfill(status=201)))
    pagina.goto(servidor + "/_instrumento/sus")

    pagina.check("input[name=s01][value='5']")
    pagina.click("button[type=submit]")

    assert enviados == []
    assert pagina.locator("[data-resumen-errores] li").count() == 9
    pagina.close()


def test_envia_todas_las_respuestas_como_enteros(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []
    pagina.route(
        "**/api/v1/instrumentos/sus/respuestas",
        lambda r: (enviados.append(json.loads(r.request.post_data)), r.fulfill(status=201)),
    )
    pagina.goto(servidor + "/_instrumento/sus")

    for i in range(1, 11):
        pagina.check(f"input[name=s{i:02d}][value='{3 if i % 2 else 2}']")
    pagina.click("button[type=submit]")
    pagina.wait_for_selector("text=quedaron guardadas")

    assert enviados[0]["version"] == "sus-es-borrador-1"
    assert enviados[0]["respuestas"]["s01"] == 3 and enviados[0]["respuestas"]["s02"] == 2
    pagina.close()
