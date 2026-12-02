"""Muro en Chromium: publicar va a revisión y lo pendiente no aparece; reaccionar una vez."""

import json


def test_publicar_queda_en_revision_y_reaccionar(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []

    def api(ruta):
        enviados.append((ruta.request.url.split("/api/v1/")[1], json.loads(ruta.request.post_data or "{}")))
        ruta.fulfill(status=201, content_type="application/json", body="{}")

    pagina.route("**/api/v1/muro/**", api)
    pagina.goto(servidor + "/_muro")

    assert "no debe verse" not in pagina.content()
    pagina.fill("#campo-texto", "Hoy logramos una mañana tranquila")
    pagina.click("text=Enviar a revisión")
    pagina.wait_for_selector("text=quedó en revisión")
    boton = pagina.locator("[data-reaccion='apoyo']").first
    antes = int(boton.locator("[data-conteo]").inner_text())
    boton.click()
    pagina.wait_for_selector("[data-reaccion=apoyo][aria-pressed=true]")
    boton.click()  # una segunda vez no suma

    cuerpo = {"tipo": "historia", "texto": "Hoy logramos una mañana tranquila", "anonima": True}
    assert enviados[0] == ("muro/publicaciones", cuerpo)
    assert enviados[1] == ("muro/publicaciones/pub-0/reacciones", {"tipo": "apoyo"})
    assert len(enviados) == 2 and int(boton.locator("[data-conteo]").inner_text()) == antes + 1
    pagina.close()
