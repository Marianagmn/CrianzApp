"""Pantallas de identidad (S3) sobre el contrato de docs/seguridad/autenticacion.md."""

import re

import pytest
from conftest import accesibilidad

PUBLICAS = {
    "/registro": "Crear tu cuenta",
    "/ingresar": "Ingresar",
    "/recuperar-clave": "Recuperar tu contraseña",
    "/verificar-correo": "Confirmar tu correo",
    "/restablecer-clave": "Crear una contraseña nueva",
}


@pytest.mark.parametrize("ruta", PUBLICAS)
def test_pantalla_publica_accesible_y_sin_cache(cliente, ruta):
    respuesta = cliente.get(ruta)

    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert PUBLICAS[ruta] in html
    assert accesibilidad.problemas(html) == []
    assert respuesta.headers["Cache-Control"] == "no-store"
    assert respuesta.headers["Referrer-Policy"] == "no-referrer"


@pytest.mark.parametrize("ruta", PUBLICAS)
def test_formulario_usa_la_api_con_csrf_y_un_modulo_propio(cliente, app, ruta):
    html = cliente.get(ruta).get_data(as_text=True)
    rutas_api = {r.rule for r in app.url_map.iter_rules()}

    assert re.search(r'<meta name="csrf-token" content="[^"]+">', html)
    assert '<script type="module" src="/static/js/formularios.js"></script>' in html
    for destino in re.findall(r'data-api="([^"]+)"', html):
        assert destino in rutas_api, destino
    for destino in re.findall(r'data-exito="([^"]+)"', html):
        assert destino.startswith("/") and not destino.startswith("//")


def test_cada_entrada_tiene_etiqueta_y_su_lugar_para_el_error(cliente):
    for ruta in PUBLICAS:
        html = cliente.get(ruta).get_data(as_text=True)
        for id_campo, nombre in re.findall(r'<input class="campo__entrada" id="(campo-[^"]+)" name="([^"]+)"', html):
            assert f'<label class="campo__etiqueta" for="{id_campo}">' in html
            assert f'id="error-{nombre}"' in html
            assert f"error-{nombre}" in html.split(f'id="{id_campo}"', 1)[1].split(">", 1)[0]  # aria-describedby


def test_autocompletado_correcto_para_gestores_de_contrasenas(cliente):
    registro = cliente.get("/registro").get_data(as_text=True)
    ingreso = cliente.get("/ingresar").get_data(as_text=True)

    assert 'name="password" type="password" autocomplete="new-password"' in registro
    assert 'name="email" type="email" autocomplete="username"' in ingreso
    assert 'name="password" type="password" autocomplete="current-password"' in ingreso


def test_contrasena_nueva_pide_la_longitud_del_servidor_y_la_confirmacion_no_se_envia(cliente):
    for ruta in ("/registro", "/restablecer-clave"):
        html = cliente.get(ruta).get_data(as_text=True)
        assert 'minlength="15"' in html  # domain/identity/modelo.validar_password
        assert re.search(r'name="confirmacion"[^>]*data-no-enviar', html)


def test_enlaces_del_correo_toman_el_token_del_fragmento(cliente):
    for ruta in ("/verificar-correo", "/restablecer-clave"):
        html = cliente.get(ruta).get_data(as_text=True)
        assert "data-token" in html
        assert "token" not in re.findall(r'name="([^"]+)"', html)  # nunca un campo visible ni en la URL


@pytest.mark.parametrize("ruta", ["/registro", "/recuperar-clave"])
def test_respuestas_neutras_no_revelan_si_la_cuenta_existe(cliente, ruta):
    html = cliente.get(ruta).get_data(as_text=True)

    assert re.search(r'data-mensaje-exito="Si (tu invitación es válida|ese correo tiene una cuenta)', html)


@pytest.mark.parametrize("ruta", ["/mi-cuenta", "/consentimientos"])
def test_pantallas_privadas_sin_sesion_invitan_a_ingresar(cliente, ruta):
    respuesta = cliente.get(ruta)

    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 401
    assert "Necesitas ingresar" in html
    assert 'href="/ingresar"' in html
    assert accesibilidad.problemas(html) == []


def test_la_api_sigue_respondiendo_json_sin_sesion(cliente):
    respuesta = cliente.get("/api/v1/me")

    assert respuesta.status_code == 401
    assert respuesta.is_json


def test_menu_ofrece_ingresar_sin_sesion_y_el_inicio_lleva_al_registro(cliente):
    html = cliente.get("/").get_data(as_text=True)

    assert '<a href="/ingresar">Ingresar</a>' in html
    assert 'href="/registro">Crear mi cuenta</a>' in html
