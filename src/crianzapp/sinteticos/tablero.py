"""Fuente sintética del tablero (S8): los mismos datos del generador, por cohorte.

Sirve para la demo 3 y el desarrollo mientras no existan los eventos reales
(telemetría de Julián, S7) ni la autorización del tablero (S8). La pantalla
muestra siempre el aviso «Datos sintéticos».
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import date, datetime, time, timedelta

from crianzapp.application.dashboard.metricas import DatosCohorte, Evento, TurnoIA
from crianzapp.sinteticos.generador import DatosSinteticos, generar

MODULOS_EN_RUTA = 12  # uno por semana del programa (supuesto de la ruta, revisable con la investigadora)


class TableroSintetico:
    def __init__(self, semilla: int = 42, cohortes: int = 3, por_cohorte: int = 12, semanas: int = 12) -> None:
        self._datos: DatosSinteticos = generar(
            semilla=semilla, cohortes=cohortes, por_cohorte=por_cohorte, semanas=semanas
        )

    def cohortes(self) -> list[str]:
        return [c.cohorte_id for c in self._datos.cohortes]

    def datos(self, cohorte: str, hasta: date) -> DatosCohorte:
        info = next((c for c in self._datos.cohortes if c.cohorte_id == cohorte), None)
        if info is None:
            raise KeyError(cohorte)
        participantes = tuple(p.participant_id for p in self._datos.participantes if p.cohorte_id == cohorte)
        miembros = set(participantes)
        eventos = tuple(
            Evento(e.participant_id, e.tipo, e.momento, e.valor)
            for e in self._datos.eventos
            if e.participant_id in miembros and e.momento.date() <= hasta
        )
        sesiones = {s.sesion_id for s in self._datos.sesiones if s.cohorte_id == cohorte and s.fecha <= hasta}
        asistencias = Counter(
            a.participant_id for a in self._datos.asistencias if a.sesion_id in sesiones and a.asistio
        )
        return DatosCohorte(
            cohorte=cohorte,
            inicio=info.inicio,
            semanas=info.semanas,
            participantes=participantes,
            eventos=eventos,
            sesiones_programadas=len(sesiones),
            asistencias=dict(asistencias),
            modulos_en_ruta=MODULOS_EN_RUTA,
            turnos=self._turnos(participantes, info.inicio, hasta),
            sentimientos=self._sentimientos(eventos),
        )

    @staticmethod
    def _sentimientos(eventos: tuple[Evento, ...]) -> tuple[str, ...]:
        """Un comentario sintético en ~40 % de los módulos completados: 60 % positivo, 25 % neutral, 15 % negativo."""
        azar = random.Random(len(eventos))  # noqa: S311  # nosec B311
        completados = sum(e.tipo == "modulo_completado" for e in eventos)
        return tuple(
            azar.choices(["positivo", "neutral", "negativo"], (60, 25, 15))[0]
            for _ in range(completados)
            if azar.random() < 0.4
        )

    @staticmethod
    def _turnos(participantes: tuple[str, ...], inicio: date, hasta: date) -> tuple[TurnoIA, ...]:
        """Turnos sintéticos del chat: ~2 por persona y semana; 70 % respondidos, 20 % abstención, 3 % escalados."""
        azar = random.Random(f"turnos-{inicio}")  # noqa: S311  # nosec B311
        turnos = []
        for dia in range((hasta - inicio).days + 1):
            fecha = inicio + timedelta(days=dia)
            for participante in participantes:
                if azar.random() > 2 / 7:
                    continue
                sorteo = azar.random()
                modo, abstencion, escalado = (
                    ("safety", False, True)
                    if sorteo < 0.03
                    else ("no_evidence", True, False)
                    if sorteo < 0.23
                    else ("agent", False, azar.random() < 0.05)
                )
                principio = azar.choices(["conexion", "empoderamiento", "correccion", None], (4, 3, 4, 1))[0]
                momento = datetime.combine(fecha, time(20))
                turnos.append(TurnoIA(participante, momento, modo, principio, abstencion, escalado))
        return tuple(turnos)

    def ultima_fecha(self) -> date:
        return max(e.momento.date() for e in self._datos.eventos)
