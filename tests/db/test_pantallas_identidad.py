"""Pantallas privadas de S3 con sesión real en PostgreSQL (helpers de test_identidad.py)."""

import importlib.util
import re
import sys
from pathlib import Path

from db import test_identidad
from db.test_identidad import AUTH, ME, login, post, registrar

# Reutiliza la fixture de Julián (app real, migraciones y rol crianzapp_app).
identidad_app = test_identidad.identidad_app

_spec = importlib.util.spec_from_file_location(
    "accesibilidad_db", Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad
_spec.loader.exec_module(accesibilidad)


def _sesion(identidad_app):
    web, admin = identidad_app
    client, email, _datos, _token = registrar(web, admin)
    assert login(client, email).status_code == 200
    return client


def test_mi_cuenta_con_sesion_es_accesible_y_pide_el_consentimiento_de_servicio(identidad_app):
    client = _sesion(identidad_app)

    respuesta = client.get("/mi-cuenta")

    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert accesibilidad.problemas(html) == []
    assert "Falta un paso" in html  # sin aceptar el servicio todavía
    assert '<a href="/mi-cuenta" aria-current="page">Mi cuenta</a>' in html  # el menú reconoce la sesión
    assert 'data-api="/api/v1/auth/logout"' in html


def test_consentimientos_por_capas_y_por_finalidad(identidad_app):
    client = _sesion(identidad_app)
    elecciones = client.get(ME + "/consents").json["choices"]

    html = client.get("/consentimientos").get_data(as_text=True)

    assert accesibilidad.problemas(html) == []
    assert "SUP-17" in html  # borrador visible hasta la firma
    for eleccion in elecciones:
        assert f'value="{eleccion["purpose"]}"' in html
        assert f"versión {eleccion['version']}" in html  # segunda capa: el texto publicado de esa versión
    assert html.count('data-valor="true"') == len(elecciones)  # cada finalidad se acepta por separado
    assert "<details>" in html


def test_aceptar_y_retirar_desde_la_pantalla_cambia_el_estado(identidad_app):
    client = _sesion(identidad_app)
    servicio = next(e for e in client.get(ME + "/consents").json["choices"] if e["purpose"] == "service")
    datos = {"purpose": "service", "version": servicio["version"]}

    assert post(client, ME + "/consents", {**datos, "accepted": True}).status_code == 204
    aceptado = client.get("/consentimientos").get_data(as_text=True)
    cuenta = client.get("/mi-cuenta").get_data(as_text=True)
    assert "✓ Aceptado" in aceptado
    assert "Retirar mi consentimiento" in aceptado
    assert "Falta un paso" not in cuenta

    assert post(client, ME + "/consents", {**datos, "accepted": False}).status_code == 204
    assert "✓ Aceptado" not in client.get("/consentimientos").get_data(as_text=True)


def test_despues_de_cerrar_sesion_las_pantallas_vuelven_a_pedir_ingreso(identidad_app):
    client = _sesion(identidad_app)

    token = re.search(r'name="csrf-token" content="([^"]+)"', client.get("/mi-cuenta").get_data(as_text=True))[1]
    assert post(client, AUTH + "logout", token=token).status_code == 204  # el token de la página sirve

    respuesta = client.get("/mi-cuenta")
    assert respuesta.status_code == 401
    assert "Necesitas ingresar" in respuesta.get_data(as_text=True)
