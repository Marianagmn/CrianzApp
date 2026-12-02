"""Repositorio de la biblioteca en PostgreSQL (implementa `RepositorioContenido`)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.application.content.biblioteca import Completitud
from crianzapp.application.privacy.consentimiento import Finalidad
from crianzapp.domain.content.modelo import (
    ContentItem,
    ContentVersion,
    Estado,
    Modulo,
    Principio,
    bloque_desde_dict,
)
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo, elecciones
from crianzapp.infrastructure.db.identidad import sesion_vigente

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
    def __init__(
        self, engine: Engine, registrar_completado: Callable[[Connection, UUID, UUID, UUID, int], None] | None = None
    ) -> None:
        self.engine = engine
        self.registrar_completado = registrar_completado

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

    def completar_vigente(self, session: SesionAutorizada, slug: str, synthetic: bool) -> Completitud:
        """Revalida sesión, consentimiento y publicación en la misma transacción que escribe (patrón S4).

        La cuenta se bloquea FOR SHARE: retirar el consentimiento la bloquea FOR UPDATE, así que
        una retirada concurrente espera o hace esperar a esta escritura; nunca se cruzan.
        """
        with self.engine.begin() as conn:
            cuenta = conn.execute(
                text("""
                SELECT id FROM identity_account
                WHERE id = :account AND active AND verified_at IS NOT NULL FOR SHARE
                """),
                {"account": session.account_id},
            ).scalar_one_or_none()
            if cuenta is None or not sesion_vigente(conn, session):
                return Completitud.SIN_SESION
            bloquear_catalogo(conn)
            vigentes = {
                e.purpose
                for e in elecciones(conn, session.account_id, synthetic)
                if e.accepted and (synthetic or not e.draft)
            }
            if Finalidad.SERVICE not in vigentes:
                return Completitud.SIN_CONSENTIMIENTO
            fila = conn.execute(
                text("""
                SELECT v.id, v.item_id, v.minutes FROM content_item i
                JOIN content_version v ON v.item_id = i.id AND v.status = 'publicada'
                WHERE i.slug = :slug FOR SHARE OF v
                """),
                {"slug": slug},
            ).one_or_none()
            if fila is None:
                return Completitud.NO_DISPONIBLE
            marca = conn.execute(
                text("""
                INSERT INTO content_completion (account_id, item_id, version_id)
                VALUES (:account, :item, :version)
                ON CONFLICT (account_id, item_id) DO NOTHING
                RETURNING item_id
                """),
                {"account": session.account_id, "item": fila.item_id, "version": fila.id},
            ).scalar_one_or_none()
            if marca is not None and self.registrar_completado is not None:
                self.registrar_completado(conn, session.account_id, fila.item_id, fila.id, fila.minutes)
            return Completitud.HECHA
