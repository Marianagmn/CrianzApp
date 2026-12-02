"""Métricas del tablero: definiciones de metricas-adherencia.md, supresión k=5 y gráficas."""

from datetime import date, datetime, timedelta

import pytest

from crianzapp.application.dashboard import metricas as m
from crianzapp.presentation import graficas
from crianzapp.sinteticos.tablero import TableroSintetico

INICIO = date(2027, 1, 4)  # lunes
PERSONAS = [f"P-{i:04d}" for i in range(1, 7)]


def _ev(p, tipo, dia, valor=None):
    return m.Evento(p, tipo, datetime.combine(INICIO + timedelta(days=dia), datetime.min.time()), valor)


def _datos(personas, eventos, **kw):
    return m.DatosCohorte("C-01", INICIO, 4, tuple(personas), tuple(eventos), **kw)


def test_dias_activos_y_respuesta_a_checkins_a_mano():
    eventos = [
        _ev("P-0001", "inicio_sesion", 0),
        _ev("P-0001", "modulo_completado", 0),
        _ev("P-0001", "inicio_sesion", 1),
    ]
    eventos += [_ev(p, "checkin_enviado", 2) for p in PERSONAS]
    eventos += [_ev(p, "checkin_respondido", 2, 3) for p in PERSONAS[:3]]

    serie = m.serie_semanal(_datos(PERSONAS, eventos), hasta=INICIO + timedelta(days=6))

    # P-0001: días 0, 1 y 2; P-0002 y P-0003: día 2 -> 5 días activos / (7 por 6) = 11,9 %.
    assert serie[0].dias_activos_pct == pytest.approx(11.9)
    assert serie[0].respuesta_checkin_pct == 50.0
    assert len(serie) == 1


def test_semana_en_curso_y_futuras_no_se_grafican():
    assert [p.semana for p in m.serie_semanal(_datos(PERSONAS, []), hasta=INICIO + timedelta(days=10))] == [1]


def test_cohorte_pequena_se_suprime_entera():
    pocas = PERSONAS[:4]

    serie = m.serie_semanal(_datos(pocas, [_ev("P-0001", "inicio_sesion", 0)]))
    resumen = m.resumen(_datos(pocas, [], sesiones_programadas=2, modulos_en_ruta=3))

    assert all(p.suprimido and p.dias_activos_pct is None for p in serie)
    assert resumen.asistencia_pct is None and resumen.completitud_pct is None


@pytest.mark.parametrize(("cuenta", "visible"), [(0, 0), (1, None), (4, None), (5, 5), (12, 12)])
def test_supresion_de_celdas_pequenas(cuenta, visible):
    assert m.suprimir(cuenta) == visible


def test_estres_por_bandas_con_el_ultimo_checkin():
    eventos = [_ev(p, "checkin_respondido", 0, 1) for p in PERSONAS]
    eventos += [_ev(p, "checkin_respondido", 3, 5) for p in PERSONAS[:5]]

    bandas = m.distribucion_estres(_datos(PERSONAS, eventos))

    assert [(b.etiqueta, b.cuenta) for b in bandas] == [("Bajo (1–2)", None), ("Medio (3)", 0), ("Alto (4–5)", 5)]


def test_embudo_y_resumen():
    eventos = [_ev(p, "modulo_completado", d) for p in PERSONAS for d in range(2)]
    eventos += [_ev("P-0001", "modulo_completado", 3)]

    embudo = m.embudo_completitud(_datos(PERSONAS, eventos, modulos_en_ruta=3))
    resumen = m.resumen(_datos(PERSONAS, eventos, modulos_en_ruta=3, sesiones_programadas=2, asistencias={"P-0001": 2}))

    assert [(e.etiqueta, e.personas) for e in embudo] == [
        ("Inscritas", 6),
        ("Completaron 1 o más", 6),
        ("Completaron 2 o más", 6),
        ("Completaron los 3", None),
    ]
    assert resumen.completitud_pct == pytest.approx(100 * 13 / 18, abs=0.1)
    assert resumen.asistencia_pct == pytest.approx(100 * 2 / 12, abs=0.1)


def test_mapa_de_calor_por_seudonimo_y_dia():
    datos = _datos(PERSONAS[:2], [_ev("P-0002", "inicio_sesion", 27)])

    calor = m.mapa_de_calor(datos, hasta=INICIO + timedelta(days=27))

    assert len(calor.dias) == 28 and calor.filas[1] == ("P-0002", (0,) * 27 + (1,))


def test_geometria_de_las_graficas():
    datos = TableroSintetico().datos("C-01", date(2027, 3, 1))
    linea = graficas.lineas(m.serie_semanal(datos, hasta=date(2027, 3, 1)))
    barras = graficas.barras(m.distribucion_estres(datos))

    assert linea["rejilla"][0]["y"] == linea["base"]  # un solo eje de 0 a 100
    for serie in linea["series"]:
        assert all(linea["x0"] <= p.x <= linea["x1"] for p in serie["puntos"])
    assert any(f["texto"] == "Oculto: menos de 5 personas" and f["largo"] == 0 for f in barras["filas"])


def test_motor_ia_escalamiento_y_autonomia_a_mano():
    def turno(modo, principio, abstencion=False, escalado=False):
        return m.TurnoIA("P-0001", datetime(2027, 1, 5), modo, principio, abstencion, escalado)

    turnos = (
        [turno("agent", "conexion")] * 6
        + [turno("no_evidence", None, abstencion=True)] * 2
        + [turno("safety", None, escalado=True)]
        + [turno("agent", "correccion", escalado=True)]
        + [turno("no_llm", None)] * 5
    )

    motor = m.motor_ia(_datos(PERSONAS, [], turnos=tuple(turnos)))

    assert motor.turnos == 10  # no_llm no cuenta
    assert motor.escalamiento_pct == 20.0
    assert motor.autonomia_pct == 60.0
    assert [(b.etiqueta, b.cuenta) for b in motor.por_principio] == [
        ("Conexión", 6),
        ("Empoderamiento", 0),
        ("Corrección", None),
    ]


def test_rc_19_4_respuesta_a_recordatorios():
    eventos = [_ev(p, "booster_enviado", 1) for p in PERSONAS] + [_ev(p, "booster_clic", 1) for p in PERSONAS[:3]]

    assert m.resumen(_datos(PERSONAS, eventos)).boosters_pct == 50.0


def test_la_linea_se_corta_en_una_semana_oculta():
    def punto(semana, valor):
        return m.PuntoSemana(semana, valor, valor, 0 if valor is None else 8, valor is None)

    linea = graficas.lineas([punto(1, 40.0), punto(2, None), punto(3, 60.0), punto(4, 70.0)])
    ruta = linea["series"][0]["ruta"].split()

    assert [r[0] for r in ruta] == ["M", "M", "L"]  # S1 queda suelta; S3→S4 sí se une
    assert linea["suprimido"] is False


def test_sin_ningun_valor_publicable_la_grafica_se_marca_oculta():
    # Supresión complementaria: la regla k deja pasar la semana pero sus valores salen ocultos.
    puntos = [m.PuntoSemana(1, None, None, 8, False), m.PuntoSemana(2, None, None, 8, False)]

    assert graficas.lineas(puntos)["suprimido"] is True
