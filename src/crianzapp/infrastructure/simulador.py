"""Carga los escenarios del simulador desde YAML versionado (recursos/simulador/)."""

from __future__ import annotations

from pathlib import Path

import yaml  # type: ignore[import-untyped]

from crianzapp.domain.simulador.motor import Criterio, Escenario

RUTA = Path(__file__).resolve().parents[1] / "recursos" / "simulador" / "escenarios.yaml"


def cargar(ruta: Path = RUTA) -> tuple[str, bool, tuple[Escenario, ...]]:
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    escenarios = tuple(
        Escenario(
            id=e["id"],
            principio=e["principio"],
            titulo=e["titulo"],
            edad=e["edad"],
            contexto=e["contexto"],
            apertura=e["apertura"],
            criterios=tuple(Criterio(c["id"], c["texto"], tuple(c["indicadores"])) for c in e["criterios"]),
            evitar=tuple(e["evitar"]),
            reacciones=dict(e["reacciones"]),
            referencia=dict(e["referencia"]),
            evitar_descripcion=e.get("evitar_descripcion", ""),
        )
        for e in datos["escenarios"]
    )
    return str(datos["version"]), bool(datos.get("borrador", True)), escenarios
