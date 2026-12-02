"""Fuente sintética del tablero (S8): los mismos datos del generador, por cohorte.

Sirve para la demo 3 y el desarrollo mientras no existan los eventos reales
(telemetría de Julián, S7) ni la autorización del tablero (S8). La pantalla
muestra siempre el aviso «Datos sintéticos».
"""

from __future__ import annotations

from collections import Counter
from datetime import date

from crianzapp.application.dashboard.metricas import DatosCohorte, Evento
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
        )

    def ultima_fecha(self) -> date:
        return max(e.momento.date() for e in self._datos.eventos)
