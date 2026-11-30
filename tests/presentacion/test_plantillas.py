"""Layout base, componentes de estado y páginas de error."""

import pytest
from accesibilidad import problemas
from flask import Flask

from crianzapp.presentation import registrar


def test_muestrario_de_componentes_pasa_la_revision_de_accesibilidad(cliente):
    respuesta = cliente.get("/_muestrario")

    assert respuesta.status_code == 200
    assert problemas(respuesta.get_data(as_text=True)) == []


def test_layout_carga_tokens_y_estilos_base(cliente):
    html = cliente.get("/_muestrario").get_data(as_text=True)

    assert "/static/css/tokens.css" in html
    assert "/static/css/base.css" in html
    assert cliente.get("/static/css/base.css").status_code == 200


def test_titulo_de_la_pestana_dice_la_pagina_y_el_sitio(cliente):
    html = cliente.get("/_muestrario").get_data(as_text=True)

    assert "<title>Muestrario de componentes · CrianzApp</title>" in html


@pytest.mark.parametrize(
    ("tipo", "rol"),
    [("exito", "status"), ("aviso", "status"), ("info", "status"), ("peligro", "alert")],
)
def test_mensajes_tienen_texto_icono_decorativo_y_rol(cliente, tipo, rol):
    html = cliente.get("/_muestrario").get_data(as_text=True)
    inicio = html.index(f'class="mensaje mensaje--{tipo}"')
    bloque = html[inicio : html.index("</div>\n</div>", inicio)]

    assert f'role="{rol}"' in bloque
    assert 'aria-hidden="true"' in bloque  # el icono no se lee
    assert "mensaje__titulo" in bloque  # y hay texto, no solo color


def test_cargando_se_anuncia_y_el_indicador_es_decorativo(cliente):
    html = cliente.get("/_muestrario").get_data(as_text=True)

    assert 'aria-busy="true"' in html
    assert '<span class="cargando__indicador" aria-hidden="true"></span>' in html


def test_404_en_html_accesible(cliente):
    respuesta = cliente.get("/no-existe")

    assert respuesta.status_code == 404
    html = respuesta.get_data(as_text=True)
    assert "No encontramos esta página" in html
    assert problemas(html) == []


def test_500_no_muestra_detalles_internos(app):
    app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
    respuesta = app.test_client().get("/_falla")

    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 500
    assert "Algo salió mal de nuestro lado" in html
    assert "detalle interno" not in html
    assert "Traceback" not in html
    assert problemas(html) == []


def test_mensajes_flash_usan_el_componente(app):
    @app.get("/_flash")
    def con_flash():
        from flask import flash, render_template

        flash("Guardado.", "exito")
        flash("Categoría desconocida.", "rara")
        return render_template("muestrario.html")

    html = app.test_client().get("/_flash").get_data(as_text=True)

    assert html.count('class="mensaje mensaje--exito"') == 2  # el del flash y el del muestrario
    assert "Categoría desconocida." in html  # una categoría rara cae en «info», no rompe la página


def test_navegacion_solo_muestra_enlaces_que_existen():
    aplicacion = Flask("crianzapp")
    registrar(aplicacion)

    with aplicacion.test_request_context("/"):
        contexto = {}
        for procesador in aplicacion.template_context_processors[None]:
            contexto.update(procesador())
        no_existe = contexto["url_si_existe"]("no.existe")

    endpoints = {endpoint for endpoint, _, _ in contexto["navegacion"]}
    assert endpoints <= set(aplicacion.view_functions)
    assert no_existe is None
