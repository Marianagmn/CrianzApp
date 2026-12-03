"""Publicación de métricas S8 con umbral por persona y supresión complementaria."""

from collections import Counter, defaultdict
from dataclasses import asdict, replace
from datetime import date, timedelta
from itertools import pairwise

from crianzapp.application.dashboard import metricas as m

K = m.K_MINIMO


def _particion(cuentas: list[int]) -> bool:
    visibles = [n for n in cuentas if n]
    return len(visibles) >= 2 and min(visibles) >= K


def _semana(datos: m.DatosCohorte, inscritos: set[str], inicio: date, numero: int) -> m.PuntoSemana:
    eventos = tuple(
        e for e in datos.eventos if e.participante in inscritos and inicio <= e.momento.date() < inicio + timedelta(7)
    )
    semana = replace(datos, inicio=inicio, semanas=1, participantes=tuple(inscritos), eventos=eventos)
    punto = m.serie_semanal(semana)[0]
    activos = {e.participante for e in eventos if e.tipo in m.ACTIVOS}
    ofrecidos = {e.participante for e in eventos if e.tipo == "checkin_enviado"}
    respondidos = {e.participante for e in eventos if e.tipo == "checkin_respondido"}
    return replace(
        punto,
        semana=numero,
        dias_activos_pct=punto.dias_activos_pct if _particion([len(activos), len(inscritos - activos)]) else None,
        respuesta_checkin_pct=(
            punto.respuesta_checkin_pct if _particion([len(respondidos), len(ofrecidos - respondidos)]) else None
        ),
    )


def _ocultar(barras: list[m.Barra]) -> list[m.Barra]:
    return [replace(barra, cuenta=None) for barra in barras]


def _motor(datos: m.DatosCohorte) -> m.MotorIA:
    original = m.motor_ia(datos)
    grupos: dict[tuple[str | None, bool, bool], set[str]] = defaultdict(set)
    for turno in datos.turnos:
        if turno.modo != "no_llm":
            autonomo = turno.modo == "agent" and not turno.escalado and not turno.abstencion
            grupos[turno.principio, turno.escalado, autonomo].add(turno.participante)
    if _particion([len(sujetos) for sujetos in grupos.values()]):
        return original
    return m.MotorIA(0, tuple(_ocultar(list(original.por_principio))), None, None)


def informe(datos: m.DatosCohorte, miembros_por_semana: list[set[str]]) -> dict[str, object]:
    """Representación publicable permanente. Ninguna celda individual se serializa."""
    n = len(datos.participantes)
    puntos = [
        _semana(datos, miembros, datos.inicio + timedelta(7 * i), i + 1)
        for i, miembros in enumerate(miembros_por_semana)
    ]
    resumen = m.resumen(datos)
    embudo = m.embudo_completitud(datos)
    acumulados = [e.personas for e in embudo]
    bandas = [
        anterior - siguiente
        for anterior, siguiente in pairwise(acumulados)
        if anterior is not None and siguiente is not None
    ]
    if any(nivel is None for nivel in acumulados) or not _particion([*bandas, acumulados[-1] or 0]):
        embudo = [replace(e, personas=None, pct=None) for e in embudo]
        resumen = replace(resumen, completitud_pct=None)
    asistentes = sum(v > 0 for v in datos.asistencias.values())
    if not _particion([asistentes, n - asistentes]):
        resumen = replace(resumen, asistencia_pct=None)

    estres = m.distribucion_estres(datos)
    estres_con_datos = {e.participante for e in datos.eventos if e.tipo == "checkin_respondido" and e.valor is not None}
    cuentas_estres = [b.cuenta for b in estres]
    if any(v is None for v in cuentas_estres) or not _particion(
        [*(v or 0 for v in cuentas_estres), n - len(estres_con_datos)]
    ):
        estres = _ocultar(estres)

    sentimiento = m.distribucion_sentimiento(datos)
    categorias = Counter(datos.sentimientos)
    if not _particion([*categorias.values(), n - len(datos.sentimientos)]):
        sentimiento = _ocultar(sentimiento)
    motor = _motor(datos)
    visible = n >= K
    return {
        "resumen": asdict(resumen) | {"participantes": n if visible else None},
        # El formato de la gráfica requiere n. El cero oculta el tamaño semanal del grupo.
        "puntos": [asdict(p) | {"n": 0} for p in puntos],
        "embudo": [asdict(e) for e in embudo],
        "estres": [asdict(b) for b in estres],
        "sentimiento": [asdict(b) for b in sentimiento],
        "motor": asdict(motor) | {"turnos": motor.turnos or None},
    }
