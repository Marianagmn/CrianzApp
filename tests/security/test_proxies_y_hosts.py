"""Cabeceras reenviadas solo desde proxies conocidos y solo hosts autorizados."""

import pytest

from .conftest import crear

HTTP = "http://localhost"
PROXY = "10.1.2.3"  # dentro de la red configurada para el proxy
INTRUSO = "203.0.113.9"  # cualquier otra dirección
FALSAS = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "crianzapp.example", "X-Forwarded-For": "6.6.6.6"}


@pytest.fixture
def detras_de_proxy():
    app = crear("produccion", CRIANZAPP_PROXIES_CONFIABLES="1", CRIANZAPP_PROXIES_REDES="10.0.0.0/8")

    @app.get("/_prueba/origen")
    def origen():
        from flask import request

        return f"{request.scheme}|{request.host}|{request.remote_addr}"

    return app


def _origen(app, remoto, cabeceras):
    return app.test_client().get(
        "/_prueba/origen", base_url=HTTP, headers=cabeceras, environ_base={"REMOTE_ADDR": remoto}
    )


def test_desde_el_proxy_se_aplican_las_cabeceras(detras_de_proxy):
    respuesta = _origen(detras_de_proxy, PROXY, FALSAS)

    assert respuesta.status_code == 200
    assert respuesta.get_data(as_text=True) == "https|crianzapp.example|6.6.6.6"


def test_desde_otra_ip_se_ignoran_aunque_haya_proxies_configurados(detras_de_proxy):
    """Quien llega directo al servidor no puede hacerse pasar por el proxy."""
    respuesta = _origen(detras_de_proxy, INTRUSO, FALSAS)

    assert respuesta.status_code == 301  # sigue siendo HTTP: se redirige a HTTPS
    assert respuesta.headers["Location"].startswith("https://localhost/")


def test_un_proxy_no_puede_imponer_un_host_no_autorizado(detras_de_proxy):
    respuesta = _origen(detras_de_proxy, PROXY, {**FALSAS, "X-Forwarded-Host": "atacante.example"})

    assert respuesta.status_code == 400


def test_con_varios_saltos_solo_cuenta_el_ultimo_proxy(detras_de_proxy):
    """Con 1 proxy, la IP del cliente es la última que agregó ese proxy, no la primera que envió el cliente."""
    cabeceras = {**FALSAS, "X-Forwarded-For": "1.1.1.1, 7.7.7.7", "X-Forwarded-Proto": "http, https"}

    assert _origen(detras_de_proxy, PROXY, cabeceras).get_data(as_text=True) == "https|crianzapp.example|7.7.7.7"


@pytest.mark.parametrize("entorno", ["desarrollo", "produccion"])
@pytest.mark.parametrize("host", ["atacante.example", "crianzapp.example.atacante.example", "127.0.0.2"])
def test_host_no_autorizado_responde_400(entorno, host):
    app = crear(entorno)
    respuesta = app.test_client().get("/health/live", base_url=HTTP, headers={"Host": host})

    assert respuesta.status_code == 400


def test_host_autorizado_con_puerto_se_acepta():
    respuesta = crear("desarrollo").test_client().get("/", base_url="http://localhost:8000")

    assert respuesta.status_code == 200


def test_la_redireccion_a_https_no_usa_un_host_inyectado():
    app = crear("produccion")
    respuesta = app.test_client().get("/", base_url=HTTP, headers={"Host": "atacante.example"})

    assert respuesta.status_code == 400  # no redirige a https://atacante.example
