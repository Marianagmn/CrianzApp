"""create_app compone la aplicación real con la capa de presentación de Mariana."""

import subprocess
import sys

import pytest

from crianzapp import create_app
from crianzapp.aplicacion import configuracion_de
from crianzapp.config import ConfiguracionInvalida
from crianzapp.presentation.salud import agregar_comprobacion

from .conftest import VARIABLES_PRUEBAS


def test_create_app_usa_la_configuracion_recibida(app, configuracion):
    assert configuracion_de(app) is configuracion
    assert app.config["TESTING"] is True
    assert app.config["SECRET_KEY"] == configuracion.secret_key


def test_sin_configuracion_valida_no_arranca(monkeypatch):
    for nombre in ("CRIANZAPP_ENTORNO", "SECRET_KEY", "DATABASE_URL"):
        monkeypatch.delenv(nombre, raising=False)

    with pytest.raises(ConfiguracionInvalida):
        create_app()


def test_lee_el_entorno_si_no_recibe_configuracion(monkeypatch):
    for nombre, valor in VARIABLES_PRUEBAS.items():
        monkeypatch.setenv(nombre, valor)

    assert configuracion_de(create_app()).entorno.value == "pruebas"


def test_instancias_independientes(configuracion):
    una, otra = create_app(configuracion), create_app(configuracion)
    agregar_comprobacion(una, "solo-en-una", lambda: True)

    assert una is not otra
    assert "solo-en-una" in una.extensions["crianzapp.comprobaciones"]
    assert "solo-en-una" not in otra.extensions["crianzapp.comprobaciones"]
    assert una.extensions["crianzapp.base_de_datos"] is not otra.extensions["crianzapp.base_de_datos"]


def test_registra_la_capa_de_presentacion_de_mariana(app):
    assert {"publico", "salud"} <= set(app.blueprints)


@pytest.mark.parametrize(
    ("ruta", "titulo"),
    [("/", "Inicio"), ("/marco-tbri", "Marco TBRI"), ("/transparencia-ia", "Transparencia de la IA")],
)
def test_paginas_publicas(cliente, ruta, titulo):
    respuesta = cliente.get(ruta)

    assert respuesta.status_code == 200
    assert f"<title>{titulo} · CrianzApp</title>" in respuesta.get_data(as_text=True)


def test_404_usa_la_pagina_de_mariana(cliente):
    respuesta = cliente.get("/no-existe")

    assert respuesta.status_code == 404
    assert "Página no encontrada" in respuesta.get_data(as_text=True)


def test_500_no_muestra_el_detalle(configuracion):
    app = create_app(configuracion)
    app.config["PROPAGATE_EXCEPTIONS"] = False  # como en producción

    @app.get("/_falla_de_prueba")  # solo existe en esta prueba
    def falla():
        raise RuntimeError("detalle interno que no debe verse")

    respuesta = app.test_client().get("/_falla_de_prueba")

    assert respuesta.status_code == 500
    assert "detalle interno" not in respuesta.get_data(as_text=True)


@pytest.mark.parametrize("recurso", ["/static/css/base.css", "/static/css/tokens.css", "/static/css/fuentes.css"])
def test_recursos_estaticos(cliente, recurso):
    assert cliente.get(recurso).status_code == 200


def test_fuente_autoalojada(cliente):
    respuesta = cliente.get("/static/fonts/atkinson-hyperlegible/atkinson-hyperlegible-400.woff2")

    assert respuesta.status_code == 200
    assert respuesta.mimetype == "font/woff2"


# --- Salud ------------------------------------------------------------------


def test_vivo_no_depende_de_nada(cliente):
    assert cliente.get("/health/live").get_json() == {"estado": "vivo"}


def test_listo_cuando_todas_las_dependencias_responden(app):
    _todas_las_dependencias_responden(app)

    assert app.test_client().get("/health/ready").get_json() == {"estado": "listo"}


def test_listo_falla_sin_detalle_si_una_dependencia_falla(app):
    def rota():
        raise ConnectionError("host interno y contraseña que no deben salir")

    agregar_comprobacion(app, "base_de_datos", rota)
    respuesta = app.test_client().get("/health/ready")

    assert respuesta.status_code == 503
    assert respuesta.get_json() == {"estado": "no_listo"}
    assert app.test_client().get("/health/live").status_code == 200  # vivo no depende de nada


# --- Sin servicios de IA ----------------------------------------------------


def test_crear_la_app_no_carga_proveedores_de_ia():
    """Crear la app no importa Groq, Tavily, el agente ni sus herramientas.

    Desde S6 sí carga `application.assistant.puertos` y `.chat` (protocolos y el
    historial, sin proveedores): el agente se inyecta solo si se habilita.
    """
    codigo = (
        "import sys; from crianzapp import create_app; from crianzapp.config import cargar_configuracion;"
        f"create_app(cargar_configuracion({VARIABLES_PRUEBAS!r}));"
        "print(sorted(m for m in sys.modules if m.startswith(('crianzapp.infrastructure.llm',"
        "'crianzapp.infrastructure.web', 'crianzapp.application.assistant.agente',"
        "'crianzapp.application.assistant.herramientas', 'groq', 'tavily'))))"
    )
    salida = subprocess.run(  # noqa: S603 (intérprete actual, código fijo de la prueba)
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True, env={"PYTHONPATH": "src"}
    )

    assert salida.stdout.strip() == "[]"


def test_importar_el_dominio_no_carga_flask():
    codigo = "import sys, crianzapp.domain.safety; print('flask' in sys.modules)"
    salida = subprocess.run(  # noqa: S603
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True, env={"PYTHONPATH": "src"}
    )

    assert salida.stdout.strip() == "False"


# --- CLI --------------------------------------------------------------------


def test_comando_verificar_no_muestra_credenciales(app, configuracion):
    _todas_las_dependencias_responden(app)
    salida = app.test_cli_runner().invoke(args=["verificar"])

    assert salida.exit_code == 0
    assert "Entorno: pruebas" in salida.output
    assert f"Base de datos: {configuracion.database_url_sin_credenciales}\n" in salida.output
    assert "sintetica" not in salida.output  # contraseña
    assert "crianzapp_app" not in salida.output  # usuario


def test_comando_verificar_falla_si_no_esta_lista(app):
    agregar_comprobacion(app, "base_de_datos", lambda: False)

    salida = app.test_cli_runner().invoke(args=["verificar"])

    assert salida.exit_code != 0
    assert "base_de_datos" in salida.output


def test_tipo_mime_de_la_fuente_no_depende_del_sistema(monkeypatch, configuracion):
    """La imagen slim no trae /etc/mime.types: la app debe registrar woff2 por su cuenta."""
    import importlib
    import mimetypes

    import crianzapp.aplicacion

    # Como en la imagen: solo la tabla interna de Python, que no conoce .woff2.
    monkeypatch.setattr(mimetypes, "knownfiles", [])
    monkeypatch.setattr(mimetypes, "_db", None)
    mimetypes.init()
    assert mimetypes.guess_type("x.woff2")[0] is None

    importlib.reload(crianzapp.aplicacion)
    respuesta = (
        crianzapp.aplicacion.create_app(configuracion)
        .test_client()
        .get("/static/fonts/atkinson-hyperlegible/atkinson-hyperlegible-700.woff2")
    )

    assert respuesta.mimetype == "font/woff2"


def _todas_las_dependencias_responden(app):
    """Estas pruebas no tienen PostgreSQL: simulan que cada dependencia registrada responde."""
    comprobaciones = app.extensions["crianzapp.comprobaciones"]
    assert {"base_de_datos", "esquema"} <= set(comprobaciones)
    for nombre in comprobaciones:
        comprobaciones[nombre] = lambda: True
