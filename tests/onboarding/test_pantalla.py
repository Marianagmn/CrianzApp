"""Pantalla de caracterización: privada, accesible y fiel al esquema."""

import importlib.util
import re
import secrets
import sys
from pathlib import Path

import pytest
from flask import render_template

from crianzapp import create_app
from crianzapp.aplicacion import RUTA_ESQUEMA_ONBOARDING
from crianzapp.config import cargar_configuracion
from crianzapp.infrastructure.esquema_onboarding import cargar_esquema

_spec = importlib.util.spec_from_file_location(
    "accesibilidad_onboarding", Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad
_spec.loader.exec_module(accesibilidad)

ESQUEMA = cargar_esquema(RUTA_ESQUEMA_ONBOARDING)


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


def _html(app):
    with app.test_request_context("/caracterizacion"):
        return render_template("onboarding/caracterizacion.html", esquema=ESQUEMA, orden=list(ESQUEMA.campos))


def test_sin_sesion_pide_ingresar_en_html(app):
    respuesta = app.test_client().get("/caracterizacion")

    assert respuesta.status_code == 401
    assert "text/html" in respuesta.content_type


def test_create_app_carga_el_esquema_entregado_por_defecto(app):
    assert app.extensions["crianzapp.esquema_onboarding"].version == ESQUEMA.version


def test_es_accesible_y_tiene_un_grupo_por_pregunta(app):
    html = _html(app)

    assert accesibilidad.problemas(html) == []
    assert html.count("<fieldset") == len(ESQUEMA.campos)
    assert html.count("<legend") == len(ESQUEMA.campos)
    assert f'data-version="{ESQUEMA.version}"' in html
    assert "Preguntas en borrador" in html  # el aviso SUP-05 sigue visible mientras draft=true


def test_las_opciones_son_exactamente_las_del_esquema(app):
    html = _html(app)

    for campo, opciones in ESQUEMA.campos.items():
        assert set(re.findall(rf'name="{campo}" value="([^"]+)"', html)) == opciones


def test_no_pide_datos_identificables_ni_tiene_codigo_en_linea(app):
    html = _html(app)

    # Solo opciones cerradas: ningún campo libre donde escribir nombres, fechas o documentos.
    assert set(re.findall(r'<input[^>]*type="([a-z]+)"', html)) == {"radio", "hidden"}
    ocultos = re.findall(r'<input type="hidden" name="([^"]+)"', html)
    assert ocultos == ["csrf_token"]
    assert "No pedimos el nombre del niño" in html
    assert "<script>" not in html and "onclick=" not in html
