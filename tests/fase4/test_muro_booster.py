"""Muro y booster (S13): solo lo aprobado se ve, XSS escapado, avatares no enlazables, clic medido."""

import importlib.util
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from flask import render_template

from crianzapp import create_app
from crianzapp.application.booster import DestinoBooster
from crianzapp.config import cargar_configuracion
from crianzapp.domain.muro.modelo import Estado, Publicacion, PublicacionInvalida, avatar, visibles
from crianzapp.sinteticos.muro import MuroSintetico

_spec = importlib.util.spec_from_file_location(
    "accesibilidad_fase4", Path(__file__).resolve().parents[1] / "presentacion" / "accesibilidad.py"
)
accesibilidad = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = accesibilidad
_spec.loader.exec_module(accesibilidad)

VARIABLES = {
    "CRIANZAPP_ENTORNO": "pruebas",
    "SECRET_KEY": secrets.token_hex(32),
    "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
}
TOKEN_VALIDO = "t" * 32
XSS = "<script>alert(1)</script><img src=x onerror=alert(2)>"


def _pub(id_, estado=Estado.APROBADA, texto="Hola", **kw):
    datos = {
        "tipo": "historia",
        "anonima": True,
        "alias": None,
        "semilla_avatar": id_,
        "creada_en": datetime(2027, 3, 1, tzinfo=UTC),
    }
    return Publicacion(id=id_, texto=texto, estado=estado, **{**datos, **kw})


class Verificador:
    def verificar(self, token):
        return DestinoBooster("envio-7", "agua-comida-y-calma") if token == TOKEN_VALIDO else None


class Clics:
    def __init__(self):
        self.registrados = []

    def registrar(self, booster_id):
        self.registrados.append(booster_id)


def test_solo_se_ven_las_aprobadas():
    publicaciones = [_pub("a"), _pub("b", Estado.PENDIENTE), _pub("c", Estado.RECHAZADA)]

    assert [p.id for p in visibles(publicaciones)] == ["a"]
    assert all(p.estado is Estado.APROBADA for p in visibles(MuroSintetico().publicaciones()))


@pytest.mark.parametrize(
    "cambios",
    [{"texto": ""}, {"texto": "x" * 501}, {"tipo": "anuncio"}, {"alias": "Juan"}, {"reacciones": {"odio": 1}}],
)
def test_publicaciones_invalidas(cambios):
    with pytest.raises(PublicacionInvalida):
        _pub("x", **cambios)


def test_avatares_deterministas_por_publicacion_y_no_por_cuenta():
    assert avatar("semilla-1") == avatar("semilla-1")
    assert len({avatar(f"semilla-{i}") for i in range(20)}) > 10  # semillas distintas, dibujos distintos


def test_feed_accesible_con_xss_escapado():
    app = create_app(cargar_configuracion(VARIABLES))
    publicaciones = [_pub("x", texto=XSS)]
    with app.test_request_context("/muro"):
        html = render_template(
            "muro/feed.html",
            publicaciones=publicaciones,
            avatares={"x": avatar("x")},
            pregunta=None,
            tipos={"historia": "Historia"},
            reacciones={"apoyo": "Te acompaño"},
            maximo=500,
            api_publicar="/api",
            api_reaccionar="/api/ID",
            api_reportar="/api/ID",
        )

    assert "<script>alert" not in html and "<img src=x" not in html
    assert accesibilidad.problemas(html) == []


def test_rutas_de_fase4_solo_con_bandera():
    apagado = create_app(cargar_configuracion(VARIABLES)).test_client()
    encendido = create_app(cargar_configuracion(VARIABLES), muro=MuroSintetico()).test_client()

    assert apagado.get("/muro").status_code == 404
    assert encendido.get("/muro").status_code == 401
    assert apagado.get(f"/b/{TOKEN_VALIDO}").status_code == 404


@pytest.mark.parametrize("token", ["corto", "t" * 31 + "!", "x" * 32])
def test_enlace_invalido_o_vencido_no_registra_clic(token):
    clics = Clics()
    cliente = create_app(cargar_configuracion(VARIABLES), booster=(Verificador(), clics)).test_client()

    respuesta = cliente.get(f"/b/{token}")

    assert respuesta.status_code in (404, 410) and clics.registrados == []


def test_enlace_valido_registra_el_clic_y_lleva_al_modulo():
    clics = Clics()
    cliente = create_app(cargar_configuracion(VARIABLES), booster=(Verificador(), clics)).test_client()

    salto = cliente.get(f"/b/{TOKEN_VALIDO}")
    pagina = cliente.get(salto.headers["Location"])

    assert salto.status_code == 303 and clics.registrados == ["envio-7"]
    assert TOKEN_VALIDO not in salto.headers["Location"]  # el token no sigue en la URL
    assert salto.headers["Cache-Control"] == "no-store"
    assert 'href="/biblioteca/modulo/agua-comida-y-calma"' in pagina.get_data(as_text=True)
    assert accesibilidad.problemas(pagina.get_data(as_text=True)) == []
    assert cliente.get("/recordatorio?modulo=../../etc").status_code == 404


def test_feed_de_solo_lectura_accesible_sin_acciones():
    app = create_app(cargar_configuracion(VARIABLES))
    with app.test_request_context("/muro"):
        html = render_template(
            "muro/feed.html",
            publicaciones=[_pub("x")],
            avatares={"x": avatar("x")},
            pregunta=None,
            tipos={"historia": "Historia"},
            reacciones={"apoyo": "Te acompaño"},
            maximo=500,
            api_publicar=None,
            api_reaccionar=None,
            api_reportar=None,
        )

    assert "Solo lectura" in html and "<form" not in html and "data-reaccion" not in html
    assert accesibilidad.problemas(html) == []
