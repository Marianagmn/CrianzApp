"""La ruta del tablero existe solo con una fuente inyectada y exige sesión."""

import secrets

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.sinteticos.tablero import TableroSintetico

VARIABLES = {
    "CRIANZAPP_ENTORNO": "pruebas",
    "SECRET_KEY": secrets.token_hex(32),
    "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
}


def test_sin_fuente_no_hay_tablero():
    assert create_app(cargar_configuracion(VARIABLES)).test_client().get("/equipo/tablero").status_code == 404


def test_con_fuente_pide_sesion():
    app = create_app(cargar_configuracion(VARIABLES), tablero=TableroSintetico())

    assert app.test_client().get("/equipo/tablero?cohorte=C-01").status_code == 401
