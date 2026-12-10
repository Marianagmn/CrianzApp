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


def test_hoy_es_el_dia_de_la_zona_del_estudio_no_el_del_servidor():
    from datetime import UTC, date, datetime

    from crianzapp.config import resolver_zona
    from crianzapp.presentation.tablero import hoy_en

    bogota = resolver_zona("America/Bogota")
    # 2027-03-08 02:00 UTC es todavía domingo 7 de marzo a las 21:00 en Colombia.
    noche = datetime(2027, 3, 8, 2, 0, tzinfo=UTC)

    assert hoy_en(UTC, noche) == date(2027, 3, 8)
    assert hoy_en(bogota, noche) == date(2027, 3, 7)


def test_la_app_pasa_la_zona_configurada_al_tablero():
    app = create_app(cargar_configuracion(VARIABLES | {"CRIANZAPP_ZONA_HORARIA": "UTC"}), tablero=TableroSintetico())

    assert str(app.extensions["crianzapp.configuracion"].zona_horaria) == "UTC"
