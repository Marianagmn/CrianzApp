"""Cabeceras de seguridad y CSP de la aplicación real, por entorno."""

import re

import pytest

from .conftest import crear

PAGINAS = ["/", "/marco-tbri", "/transparencia-ia"]
# En staging y producción PREFERRED_URL_SCHEME es https y el cliente de pruebas
# lo usaría por defecto: las pruebas de HTTP plano lo fijan explícitamente.
HTTP = "http://localhost"
HTTPS = "https://crianzapp.example"


def directivas(respuesta) -> dict[str, str]:
    csp = respuesta.headers["Content-Security-Policy"]
    partes = (d.strip().split(" ", 1) for d in csp.split(";") if d.strip())
    return {p[0]: (p[1] if len(p) > 1 else "") for p in partes}


@pytest.mark.parametrize("ruta", PAGINAS)
def test_csp_restrictiva_en_las_paginas_publicas(desarrollo, ruta):
    respuesta = desarrollo.test_client().get(ruta)
    csp = respuesta.headers["Content-Security-Policy"]
    d = directivas(respuesta)

    assert respuesta.status_code == 200
    for prohibido in ("unsafe-inline", "unsafe-eval", "*", "http:", "https:", "data:"):
        assert prohibido not in csp
    assert d["default-src"] == "'self'"
    assert d["object-src"] == "'none'"
    assert d["base-uri"] == "'none'"
    assert d["frame-ancestors"] == "'none'"
    assert d["form-action"] == "'self'"
    assert re.fullmatch(r"'self' 'nonce-[A-Za-z0-9_\-+/=]+'", d["script-src"])


@pytest.mark.parametrize("ruta", PAGINAS)
def test_las_paginas_no_necesitan_relajar_la_csp(desarrollo, ruta):
    """Sin scripts ni estilos en línea: la CSP estricta no rompe nada de la interfaz."""
    html = desarrollo.test_client().get(ruta).get_data(as_text=True)

    assert "<script" not in html
    assert 'style="' not in html
    assert not re.search(r"\son[a-z]+=", html)  # manejadores de eventos en línea


def test_cabeceras_basicas(desarrollo):
    h = desarrollo.test_client().get("/").headers

    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] == "same-origin"
    assert "camera=()" in h["Permissions-Policy"]
    assert "geolocation=()" in h["Permissions-Policy"]


def test_el_nonce_cambia_en_cada_peticion_y_llega_a_las_plantillas(desarrollo):
    cliente = desarrollo.test_client()
    a, b = cliente.get("/_prueba/nonce"), cliente.get("/_prueba/nonce")

    assert a.get_data(as_text=True) != b.get_data(as_text=True)
    assert f"'nonce-{a.get_data(as_text=True)}'" in a.headers["Content-Security-Policy"]


# --- HTTP en local, HTTPS en staging y producción ----------------------------


def test_desarrollo_por_http_sin_redireccion_ni_hsts(desarrollo):
    respuesta = desarrollo.test_client().get("/")

    assert respuesta.status_code == 200
    assert "Strict-Transport-Security" not in respuesta.headers
    assert "upgrade-insecure-requests" not in respuesta.headers["Content-Security-Policy"]


@pytest.mark.parametrize("entorno", ["staging", "produccion"])
def test_http_redirige_a_https_en_entornos_reales(entorno):
    respuesta = crear(entorno).test_client().get("/marco-tbri", base_url=HTTP)

    assert respuesta.status_code == 301
    assert respuesta.headers["Location"].startswith("https://")


def test_https_en_produccion_lleva_hsts_y_upgrade(produccion):
    respuesta = produccion.test_client().get("/", base_url=HTTPS)

    assert respuesta.status_code == 200
    assert respuesta.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert "upgrade-insecure-requests" in respuesta.headers["Content-Security-Policy"]


@pytest.mark.parametrize("ruta", ["/health/live", "/health/ready"])
def test_la_salud_no_redirige_para_el_orquestador(produccion, ruta):
    assert produccion.test_client().get(ruta, base_url=HTTP).status_code in (200, 503)


def test_produccion_sin_proxy_confiable_ignora_x_forwarded_proto(produccion):
    """Con 0 proxies, un cliente no puede hacerse pasar por HTTPS con una cabecera."""
    respuesta = produccion.test_client().get("/", base_url=HTTP, headers={"X-Forwarded-Proto": "https"})

    assert respuesta.status_code == 301


def test_produccion_detras_de_un_proxy_confiable():
    app = crear("produccion", CRIANZAPP_PROXIES_CONFIABLES="1", CRIANZAPP_PROXIES_REDES="127.0.0.0/8")
    respuesta = app.test_client().get("/_prueba/esquema", base_url=HTTP, headers={"X-Forwarded-Proto": "https"})

    assert respuesta.status_code == 200  # sin bucle de redirección
    assert respuesta.get_data(as_text=True) == "https"
    assert "Strict-Transport-Security" in respuesta.headers


# --- Cookies ----------------------------------------------------------------


def test_cookie_de_sesion_en_desarrollo(desarrollo):
    cookie = desarrollo.test_client().get("/_prueba/sesion").headers["Set-Cookie"]

    assert cookie.startswith("crianzapp=")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie  # HTTP local


def test_cookie_de_sesion_en_produccion(produccion):
    cookie = produccion.test_client().get("/_prueba/sesion", base_url=HTTPS).headers["Set-Cookie"]

    assert cookie.startswith("__Host-crianzapp=")
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Domain=" not in cookie


def test_sin_proxy_confiable_no_se_puede_falsear_la_ip_ni_el_host(desarrollo):
    @desarrollo.get("/_prueba/origen")
    def origen():
        from flask import request

        return f"{request.remote_addr}|{request.host}"

    respuesta = desarrollo.test_client().get(
        "/_prueba/origen", base_url=HTTP, headers={"X-Forwarded-For": "6.6.6.6", "X-Forwarded-Host": "malo.example"}
    )

    assert respuesta.get_data(as_text=True) == "127.0.0.1|localhost"
