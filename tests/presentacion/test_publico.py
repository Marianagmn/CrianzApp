"""Páginas públicas: inicio, marco TBRI (RC-01) y transparencia de la IA (RC-04)."""

import re

import pytest
from accesibilidad import problemas

PAGINAS = {
    "/": ("publico.inicio", "Criar con conexión"),
    "/marco-tbri": ("publico.marco_tbri", "El marco TBRI"),
    "/transparencia-ia": ("publico.transparencia", "Cómo usamos la inteligencia artificial"),
}


@pytest.mark.parametrize("ruta", PAGINAS)
def test_pagina_publica_responde_sin_sesion_y_pasa_accesibilidad(cliente, ruta):
    respuesta = cliente.get(ruta)

    assert respuesta.status_code == 200
    html = respuesta.get_data(as_text=True)
    assert PAGINAS[ruta][1] in html
    assert problemas(html) == []


@pytest.mark.parametrize("ruta", PAGINAS)
def test_el_menu_marca_solo_la_pagina_actual(cliente, ruta):
    html = cliente.get(ruta).get_data(as_text=True)
    actuales = re.findall(r'<a href="([^"]+)" aria-current="page">', html)

    assert actuales == [ruta]


@pytest.mark.parametrize("ruta", PAGINAS)
def test_no_carga_recursos_externos(cliente, ruta):
    # La CSP de S2 solo permitirá el propio origen (y luego el dominio aprobado del video).
    html = cliente.get(ruta).get_data(as_text=True)

    assert not re.search(r'(src|href)="https?://', html)


@pytest.mark.parametrize("ruta", PAGINAS)
def test_textos_provisionales_estan_marcados(cliente, ruta):
    # Los textos los revisa la investigadora (SUP-17, demo 1); hasta entonces se ven como borrador.
    assert "Texto provisional" in cliente.get(ruta).get_data(as_text=True)


def test_inicio_no_enlaza_un_registro_que_aun_no_existe(cliente):
    html = cliente.get("/").get_data(as_text=True)

    assert "El registro abre pronto" in html
    assert "Crear mi cuenta" not in html


def test_marco_tbri_tiene_lugar_para_el_video_y_los_tres_principios(cliente):
    html = cliente.get("/marco-tbri").get_data(as_text=True)

    assert '<figure class="medio"' in html
    assert "<figcaption" in html
    assert "subtítulos" in html  # RC-01: el video llega con subtítulos y transcripción
    for principio in ("conexion", "empoderamiento", "correccion"):
        assert f'id="{principio}"' in html


def test_transparencia_dice_lo_que_la_ia_no_hace_y_que_no_guarda_conversaciones(cliente):
    html = cliente.get("/transparencia-ia").get_data(as_text=True)

    assert "Complementa, no reemplaza." in html  # RC-04
    assert "No diagnostica." in html
    assert "No guardamos el texto de tus conversaciones." in html  # ADR-005
    assert "Todavía no está activo" in html  # no promete algo que aún no existe


@pytest.mark.parametrize("ruta", PAGINAS)
def test_toda_pagina_publica_muestra_las_lineas_de_ayuda(cliente, ruta):
    html = cliente.get(ruta).get_data(as_text=True)

    assert "línea 123" in html
    assert "línea 141" in html
