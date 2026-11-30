"""Los wireframes generados están al día y son SVG accesibles."""

import xml.etree.ElementTree as ET

import pytest

from design import wireframes

SVG = "{http://www.w3.org/2000/svg}"


def test_wireframes_estan_al_dia():
    assert wireframes.main(["--comprobar"]) == 0


@pytest.mark.parametrize("nombre", list(wireframes.PANTALLAS))
def test_cada_wireframe_es_svg_valido_con_titulo(nombre):
    # El SVG lo genera el propio repositorio en esta prueba; no es entrada externa.
    raiz = ET.fromstring(wireframes.PANTALLAS[nombre]().svg())  # noqa: S314

    assert raiz.tag == f"{SVG}svg"
    assert raiz.get("role") == "img"
    assert raiz.find(f"{SVG}title").text.startswith("Wireframe:")
    assert raiz.find(f"{SVG}desc").text


def test_botones_respetan_el_objetivo_tactil():
    assert wireframes.TACTIL >= 44
