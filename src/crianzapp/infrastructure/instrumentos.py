"""Carga de instrumentos desde YAML versionado (recursos/instrumentos/)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from crianzapp.domain.instruments.escalas import Instrumento, InstrumentoInvalido, Item

RUTA = Path(__file__).resolve().parents[1] / "recursos" / "instrumentos"


def cargar(codigo: str, ruta: Path = RUTA) -> Instrumento:
    archivo = ruta / f"{codigo}.yaml"
    if archivo.parent != ruta or not archivo.is_file():
        raise InstrumentoInvalido(f"No existe el instrumento {codigo!r}")
    datos = yaml.safe_load(archivo.read_text(encoding="utf-8"))
    return desde_definicion(datos)


def desde_definicion(datos: Mapping[str, Any]) -> Instrumento:
    try:
        return Instrumento(
            codigo=datos["codigo"],
            nombre=datos["nombre"],
            version=str(datos["version"]),
            metodo=datos["metodo"],
            minimo=int(datos["minimo"]),
            maximo=int(datos["maximo"]),
            anclas=(datos["anclas"][0], datos["anclas"][1]),
            items=tuple(Item(i["id"], i["texto"], bool(i.get("inverso", False))) for i in datos["items"]),
            subescalas={k: tuple(v) for k, v in (datos.get("subescalas") or {}).items()},
            borrador=bool(datos.get("borrador", True)),
            fuente=datos.get("fuente", ""),
            licencia=datos.get("licencia", ""),
        )
    except (KeyError, TypeError, IndexError) as error:
        raise InstrumentoInvalido("Estructura de instrumento inválida") from error


def disponibles(ruta: Path = RUTA) -> list[str]:
    return sorted(p.stem for p in ruta.glob("*.yaml"))
