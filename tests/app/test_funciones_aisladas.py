"""Las piezas sin sus controles de seguridad solo se inyectan en desarrollo y pruebas.

Asistente (S6), tablero (S8), simulador (S11), muro y booster (S13) dependen hoy de
argumentos de `create_app`. Gunicorn no los pasa; aquí se comprueba que, aunque alguien
los pase, staging y producción no arrancan con ellos.
"""

from dataclasses import replace

import pytest

from crianzapp import create_app
from crianzapp.aplicacion import PENDIENTES_DE_CONTROLES
from crianzapp.config import ConfiguracionInvalida, Entorno


class _Cualquiera:
    """Doble mínimo: la guarda decide antes de usar la pieza."""


PIEZAS = {
    "asistente": {"asistente": _Cualquiera()},
    "tablero": {"tablero": _Cualquiera()},
    "simulador": {"simulador": True},
    "muro": {"muro": _Cualquiera()},
    "booster": {"booster": (_Cualquiera(), _Cualquiera())},
    "vision": {"vision": _Cualquiera()},
}


@pytest.mark.parametrize("entorno", [Entorno.STAGING, Entorno.PRODUCCION])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_staging_y_produccion_rechazan_piezas_sin_controles(configuracion, entorno, pieza):
    with pytest.raises(ConfiguracionInvalida) as error:
        create_app(replace(configuracion, entorno=entorno), **PIEZAS[pieza])

    (problema,) = error.value.problemas
    assert problema.startswith(f"{pieza}: no se habilita en {entorno.value}")
    assert PENDIENTES_DE_CONTROLES[pieza] in problema


def test_varias_piezas_se_reportan_juntas(configuracion):
    todas = {k: v for opciones in PIEZAS.values() for k, v in opciones.items()}
    with pytest.raises(ConfiguracionInvalida) as error:
        create_app(replace(configuracion, entorno=Entorno.PRODUCCION), **todas)

    assert [p.split(":")[0] for p in error.value.problemas] == list(PIEZAS)


def test_cada_pieza_pendiente_tiene_su_guarda():
    assert set(PENDIENTES_DE_CONTROLES) == set(PIEZAS)


@pytest.mark.parametrize("entorno", [Entorno.STAGING, Entorno.PRODUCCION])
def test_la_app_de_gunicorn_no_expone_piezas_pendientes(configuracion, entorno):
    """Lo que arranca el contenedor: `create_app()` sin argumentos de piezas."""
    app = create_app(replace(configuracion, entorno=entorno))
    rutas = {regla.rule for regla in app.url_map.iter_rules()}

    assert not {"/equipo/tablero", "/practicar", "/muro", "/b/<token>", "/recordatorio"} & rutas
    assert {"/mi-cuenta/apoyo", "/equipo/apoyo", "/api/v1/support/requests"}.isdisjoint(rutas)
    # El chat existe como pantalla y API, pero sin agente responde 503 «no disponible»
    # (ADR-010; con sesión real lo prueba tests/db/test_chat.py).
    assert "/api/v1/assistant/messages" in rutas


@pytest.mark.parametrize("entorno", [Entorno.DESARROLLO, Entorno.PRUEBAS])
def test_desarrollo_y_pruebas_admiten_piezas_sinteticas(configuracion, entorno):
    from crianzapp.sinteticos.muro import MuroSintetico
    from crianzapp.sinteticos.tablero import TableroSintetico

    app = create_app(
        replace(configuracion, entorno=entorno), tablero=TableroSintetico(), simulador=True, muro=MuroSintetico()
    )
    rutas = {regla.rule for regla in app.url_map.iter_rules()}

    assert {"/equipo/tablero", "/practicar", "/muro"} <= rutas
