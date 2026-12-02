"""Plantillas de la biblioteca: accesibles, con cada formato y sin ejecutar contenido."""

import importlib.util
import secrets
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from flask import render_template

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.domain.content.modelo import (
    ContentItem,
    ContentVersion,
    Descargable,
    Estado,
    EstadoAltText,
    Infografia,
    Modulo,
    Principio,
    Resumen,
    Texto,
    Video,
)
from crianzapp.presentation.biblioteca import NOMBRES
from crianzapp.sinteticos.contenido_ejemplo import MODULOS

_spec = importlib.util.spec_from_file_location(
    "accesibilidad_contenido", Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad
_spec.loader.exec_module(accesibilidad)

XSS = '<script>alert("x")</script><img src=x onerror=alert(1)>'


@pytest.fixture
def app():
    return create_app(
        cargar_configuracion(
            {
                "CRIANZAPP_ENTORNO": "pruebas",
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
            }
        )
    )


def _render(app, plantilla, **contexto):
    with app.test_request_context("/biblioteca"):
        return render_template(plantilla, nombres=NOMBRES, completados=frozenset(), **contexto)


def _modulo(bloques, titulo="Módulo"):
    item = ContentItem(uuid4(), "modulo-prueba", Principio.CORRECCION, 1)
    version = ContentVersion(uuid4(), item.id, 1, Estado.PUBLICADA, titulo, "Descripción", 12, tuple(bloques))
    return Modulo(item, version)


@pytest.mark.parametrize("par", MODULOS, ids=lambda par: par[0].slug)
def test_los_modulos_de_ejemplo_son_accesibles(app, par):
    html = _render(app, "biblioteca/modulo.html", modulo=Modulo(*par))

    assert accesibilidad.problemas(html) == []
    assert "Marcar como completado" in html


def test_cada_formato_se_muestra_con_su_alternativa(app):
    modulo = _modulo(
        [
            Texto("Sección", ("Párrafo.",)),
            Infografia("ejemplo/a.png", "Pasos", "Tres pasos.", EstadoAltText.APROBADO, "Tres pasos."),
            Video("https://www.youtube-nocookie.com/embed/abc", "Un video", "Lo que se dice en el video."),
            Resumen(("Recordar esto.",)),
            Descargable("guias/guia.pdf", "la guía", "application/pdf", 20_480),
        ]
    )

    html = _render(app, "biblioteca/modulo.html", modulo=modulo)

    assert accesibilidad.problemas(html) == []
    assert 'alt="Tres pasos."' in html
    assert 'title="Video: Un video"' in html and "Leer la transcripción" in html
    assert 'sandbox="allow-scripts allow-same-origin allow-presentation"' in html
    assert "Para recordar" in html
    assert "Descargar la guía (PDF, 20 KB)" in html


def test_el_contenido_se_escapa_xss(app):
    modulo = _modulo([Texto(XSS[:120], (XSS,)), Resumen((XSS,))], titulo=XSS[:120])

    html = _render(app, "biblioteca/modulo.html", modulo=modulo)

    assert "<script>alert" not in html and "<img src=x" not in html
    assert "&lt;script&gt;" in html


def test_indice_con_principio_vacio_lo_dice(app):
    por_principio = {p: [] for p in Principio}
    descripciones = dict.fromkeys(Principio, "Descripción.")

    html = _render(app, "biblioteca/indice.html", por_principio=por_principio, descripciones=descripciones)

    assert accesibilidad.problemas(html) == []
    assert html.count("Todavía no hay módulos publicados") == 3


def test_sin_sesion_la_biblioteca_pide_ingresar(app):
    cliente = app.test_client()

    for ruta in ("/biblioteca", "/biblioteca/conexion", "/biblioteca/modulo/cualquiera"):
        assert cliente.get(ruta).status_code == 401
    assert cliente.post("/api/v1/content/modules/x/completion").status_code in (400, 401)  # CSRF o sesión
