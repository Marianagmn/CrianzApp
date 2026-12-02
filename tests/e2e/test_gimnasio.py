"""Gimnasio en Chromium: el cliente no conoce la respuesta y muestra la corrección del servidor."""

import json


def test_reto_envia_la_eleccion_y_muestra_la_explicacion(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []

    def api(ruta):
        enviados.append(json.loads(ruta.request.post_data))
        cuerpo = {
            "correcta": False,
            "explicacion": "Antes de comer la energía baja.",
            "respuesta_correcta": "Hambre o sed",
            "insignias_nuevas": ["Primer paso"],
        }
        ruta.fulfill(status=200, content_type="application/json", body=json.dumps(cuerpo))

    pagina.route("**/api/v1/gimnasio/respuestas", api)
    pagina.goto(servidor + "/_gimnasio/reto/nc01")
    html = pagina.content()
    pagina.click("[data-respuesta='conexion']")
    pagina.wait_for_selector("text=Ganaste la insignia")

    assert enviados == [{"item": "nc01", "respuesta": "conexion"}]
    assert "hambre_sed" not in html.split("data-respuesta")[0]  # la correcta no viaja en la página
    assert "Respuesta esperada: Hambre o sed." in pagina.inner_text("[data-resultado]")
    pagina.close()


def test_verdadero_falso_envia_booleano(navegador, servidor):
    pagina = navegador.new_page()
    enviados = []
    pagina.route(
        "**/api/v1/gimnasio/respuestas",
        lambda r: (
            enviados.append(json.loads(r.request.post_data)),
            r.fulfill(status=200, content_type="application/json", body='{"correcta": true, "explicacion": "x"}'),
        ),
    )
    pagina.goto(servidor + "/_gimnasio/reto/vf02")
    pagina.click("[data-respuesta='false']")
    pagina.wait_for_selector("text=Bien visto")

    assert enviados == [{"item": "vf02", "respuesta": False}]
    pagina.close()


def test_progreso_sin_depender_del_color(navegador, servidor):
    pagina = navegador.new_page()
    pagina.goto(servidor + "/_gimnasio/progreso")

    estados = pagina.locator(".insignia__estado").all_inner_texts()
    pagina.close()

    assert estados == ["Bloqueada · 3 de 7", "Bloqueada · 1 de 6", "Obtenida"]
