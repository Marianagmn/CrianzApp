"""CSRF de Flask-WTF activo en la aplicación real, también en el entorno pruebas."""

import importlib.util
import re
import secrets
import sys
from pathlib import Path

import pytest

from .conftest import crear

# Verificador estático de accesibilidad de Mariana (tests/presentacion/accesibilidad.py).
_ruta = Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
_spec = importlib.util.spec_from_file_location("accesibilidad_presentacion", _ruta)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad
_spec.loader.exec_module(accesibilidad)


@pytest.fixture(params=["desarrollo", "pruebas"])
def cliente(request):
    return crear(request.param).test_client()


def token(cliente) -> str:
    html = cliente.get("/_prueba/formulario").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def test_post_sin_token_se_rechaza(cliente):
    respuesta = cliente.post("/_prueba/formulario", data={"dato": "x"})

    assert respuesta.status_code == 400
    assert "recibido" not in respuesta.get_data(as_text=True)


def test_post_con_token_de_otra_sesion_se_rechaza(cliente):
    otro = crear("desarrollo").test_client()

    respuesta = cliente.post("/_prueba/formulario", data={"csrf_token": token(otro)})

    assert respuesta.status_code == 400


def test_post_con_token_valido_se_acepta(cliente):
    respuesta = cliente.post("/_prueba/formulario", data={"csrf_token": token(cliente)})

    assert respuesta.status_code == 200
    assert respuesta.get_data(as_text=True) == "recibido"


def test_el_error_csrf_es_comprensible_accesible_y_sin_detalle(cliente):
    respuesta = cliente.post("/_prueba/formulario")
    html = respuesta.get_data(as_text=True)

    assert "No pudimos procesar el envío" in html
    assert "csrf" not in html.lower()  # no revela el mecanismo ni el motivo
    assert accesibilidad.problemas(html) == []


def test_las_rutas_de_prueba_no_existen_en_la_app_real():
    from crianzapp import create_app
    from crianzapp.config import cargar_configuracion

    from .conftest import BASE_SINTETICA

    app = create_app(
        cargar_configuracion(
            {
                "CRIANZAPP_ENTORNO": "desarrollo",
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE_URL": BASE_SINTETICA.format("crianzapp"),
            }
        )
    )

    assert not [r.rule for r in app.url_map.iter_rules() if r.rule.startswith("/_")]
