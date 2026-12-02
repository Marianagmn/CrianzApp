"""Banco de ítems del gimnasio y su corrección (S12, RC-17).

`corregir` es la regla única que usa el servidor de Julián para validar cada
respuesta: el navegador solo envía la elección y recibe si fue correcta y la
explicación. Las insignias se definen aquí; otorgarlas (sin duplicar, sin
ranking) es del motor de reglas de Julián.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

RUTA = Path(__file__).resolve().parents[2] / "recursos" / "gimnasio" / "banco.yaml"
TIPOS = frozenset({"necesidad", "verdadero_falso"})


class RespuestaInvalida(ValueError):
    pass


@dataclass(frozen=True)
class ItemGimnasio:
    id: str
    tipo: str
    principio: str
    texto: str
    correcta: str | bool
    explicacion: str


@dataclass(frozen=True)
class Insignia:
    codigo: str
    nombre: str
    criterio: str
    meta: int
    principio: str | None


@dataclass(frozen=True)
class Banco:
    version: str
    borrador: bool
    necesidades: dict[str, str]
    items: tuple[ItemGimnasio, ...]
    insignias: tuple[Insignia, ...]

    def item(self, id_: str) -> ItemGimnasio:
        for item in self.items:
            if item.id == id_:
                return item
        raise RespuestaInvalida("Ítem inexistente.")


@dataclass(frozen=True)
class Correccion:
    correcta: bool
    explicacion: str
    respuesta_correcta: str


def cargar(ruta: Path = RUTA) -> Banco:
    datos: dict[str, Any] = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    necesidades = {k: datos["etiquetas_necesidad"][k] for k in datos["necesidades"]}
    items = []
    for i in datos["items"]:
        if i["tipo"] not in TIPOS:
            raise ValueError(f"{i['id']}: tipo desconocido")
        if i["tipo"] == "necesidad" and i["correcta"] not in necesidades:
            raise ValueError(f"{i['id']}: necesidad desconocida")
        if i["tipo"] == "verdadero_falso" and not isinstance(i["correcta"], bool):
            raise ValueError(f"{i['id']}: la respuesta de verdadero/falso debe ser booleana")
        items.append(ItemGimnasio(i["id"], i["tipo"], i["principio"], i["texto"], i["correcta"], i["explicacion"]))
    if len({i.id for i in items}) != len(items):
        raise ValueError("Ítems repetidos")
    insignias = tuple(Insignia(**x) for x in datos["insignias"])
    return Banco(str(datos["version"]), bool(datos.get("borrador", True)), necesidades, tuple(items), insignias)


def corregir(banco: Banco, id_: str, respuesta: object) -> Correccion:
    item = banco.item(id_)
    if item.tipo == "necesidad":
        if not isinstance(respuesta, str) or respuesta not in banco.necesidades:
            raise RespuestaInvalida("Elige una de las necesidades.")
        return Correccion(respuesta == item.correcta, item.explicacion, banco.necesidades[str(item.correcta)])
    if not isinstance(respuesta, bool):
        raise RespuestaInvalida("Responde verdadero o falso.")
    return Correccion(respuesta is item.correcta, item.explicacion, "Verdadero" if item.correcta else "Falso")


def para_el_cliente(item: ItemGimnasio) -> dict[str, str]:
    """Lo que se envía al navegador: sin la respuesta correcta ni la explicación."""
    return {"id": item.id, "tipo": item.tipo, "principio": item.principio, "texto": item.texto}
