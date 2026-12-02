"""Las celdas ocultas no se reconstruyen con subtotales o denominadores publicados."""

from datetime import UTC, date, datetime

import pytest

from crianzapp.application.dashboard.metricas import DatosCohorte, Evento, TurnoIA
from crianzapp.application.dashboard.privacidad import informe
from crianzapp.presentation.tablero_estudio import _celda

AHORA = datetime(2026, 11, 9, tzinfo=UTC)


def test_el_embudo_y_sus_resumenes_se_suprimen_si_una_diferencia_es_pequena():
    ids = tuple(str(n) for n in range(12))
    eventos = tuple(Evento(p, "modulo_completado", AHORA) for p in ids[:11])
    datos = DatosCohorte("C-01", date(2026, 11, 9), 1, ids, eventos, modulos_en_ruta=1)
    salida = informe(datos, [set(ids)])
    assert salida["resumen"]["completitud_pct"] is None
    assert all(escalon["personas"] is None and escalon["pct"] is None for escalon in salida["embudo"])


def test_turnos_de_una_persona_no_superan_el_umbral_y_se_omite_el_total():
    ids = tuple(str(n) for n in range(12))
    turnos = tuple(TurnoIA(ids[0], AHORA, "agent", "conexion", False, False) for _ in range(20))
    datos = DatosCohorte("C-01", date(2026, 11, 9), 1, ids, (), turnos=turnos)
    salida = informe(datos, [set(ids)])
    assert salida["motor"]["turnos"] is None
    assert all(principio["cuenta"] is None for principio in salida["motor"]["por_principio"])


def test_la_semana_solo_publica_si_hay_apoyo_en_ambos_lados():
    ids = tuple(str(n) for n in range(12))
    eventos = tuple(Evento(p, "inicio_sesion", AHORA) for p in ids[:6])
    datos = DatosCohorte("C-01", date(2026, 11, 9), 1, ids, eventos)
    (legible,) = informe(datos, [set(ids)])["puntos"]
    (oculta,) = informe(datos, [set(ids[:7])])["puntos"]
    assert legible["dias_activos_pct"] == 7.1
    assert oculta["dias_activos_pct"] is None
    assert legible["n"] == oculta["n"] == 0


@pytest.mark.parametrize("valor", ["=dato", " +dato", "@dato", "-dato", "\tdato", "\rdato", "\ndato"])
def test_csv_neutraliza_celdas_activas(valor):
    assert _celda(valor) == "'" + valor
