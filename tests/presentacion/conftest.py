import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
# El paquete vive en src/ y todavía no es instalable (pyproject solo configura herramientas).
sys.path.insert(0, str(RAIZ / "src"))

from flask import Flask, render_template  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402

from crianzapp.presentation import registrar  # noqa: E402


@pytest.fixture
def app():
    """App mínima con la capa de presentación, sin create_app (lo trae Julián en S2).

    Flask("crianzapp") ubica templates/ y static/ dentro del paquete, como hará
    la composición real.
    """
    aplicacion = Flask("crianzapp")
    aplicacion.config.update(TESTING=True, SECRET_KEY="solo-para-pruebas")  # noqa: S106 (clave de prueba, no es un secreto)
    registrar(aplicacion)

    # Plantillas que solo existen para las pruebas (p. ej. el muestrario de componentes).
    aplicacion.jinja_loader = ChoiceLoader(
        [aplicacion.jinja_loader, FileSystemLoader(str(Path(__file__).parent / "plantillas"))]
    )

    @aplicacion.get("/_muestrario")
    def muestrario():
        return render_template("muestrario.html")

    @aplicacion.get("/_falla")
    def falla():
        raise RuntimeError("detalle interno que no debe verse")

    return aplicacion


@pytest.fixture
def cliente(app):
    return app.test_client()
