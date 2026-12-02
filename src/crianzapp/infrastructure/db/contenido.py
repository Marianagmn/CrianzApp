"""Repositorio de la biblioteca en PostgreSQL (implementa `RepositorioContenido`)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, text

from crianzapp.domain.content.modelo import (
    ContentItem,
    ContentVersion,
    Estado,
    Modulo,
    Principio,
    bloque_desde_dict,
)

_PUBLICADOS = """
    SELECT i.id AS item_id, i.slug, i.principle, i.position,
           v.id, v.number, v.status, v.title, v.description, v.minutes, v.blocks, v.published_at
    FROM content_item i
    JOIN content_version v ON v.item_id = i.id AND v.status = 'publicada'
"""


def _modulo(fila: Any) -> Modulo:
    item = ContentItem(id=fila.item_id, slug=fila.slug, principio=Principio(fila.principle), orden=fila.position)
    version = ContentVersion(
        id=fila.id,
        item_id=fila.item_id,
        numero=fila.number,
        estado=Estado(fila.status),
        titulo=fila.title,
        descripcion=fila.description,
        minutos=fila.minutes,
        bloques=tuple(bloque_desde_dict(b) for b in fila.blocks),
        publicada_en=fila.published_at,
    )
    return Modulo(item=item, version=version)


class ContenidoPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def publicados(self, principio: Principio | None = None) -> Sequence[Modulo]:
        filtro = "WHERE i.principle = :principio" if principio is not None else ""
        with self.engine.connect() as conn:
            filas = conn.execute(
                text(f"{_PUBLICADOS} {filtro} ORDER BY i.principle, i.position, i.slug"),
                {"principio": principio.value if principio else None},
            ).all()
        return [_modulo(f) for f in filas]

    def publicado(self, slug: str) -> Modulo | None:
        with self.engine.connect() as conn:
            fila = conn.execute(text(f"{_PUBLICADOS} WHERE i.slug = :slug"), {"slug": slug}).first()
        return _modulo(fila) if fila is not None else None

    def completados(self, account: UUID) -> frozenset[UUID]:
        with self.engine.connect() as conn:
            filas = conn.execute(
                text("SELECT item_id FROM content_completion WHERE account_id = :account"), {"account": account}
            ).scalars()
            return frozenset(filas)

    def marcar_completado(self, account: UUID, item: UUID, version: UUID) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("""
                INSERT INTO content_completion (account_id, item_id, version_id)
                VALUES (:account, :item, :version)
                ON CONFLICT (account_id, item_id) DO NOTHING
                """),
                {"account": account, "item": item, "version": version},
            )
