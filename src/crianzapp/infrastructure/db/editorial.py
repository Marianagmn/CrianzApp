"""Persistencia del flujo editorial (implementa `RepositorioEditorial`, migración 0009)."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Evento
from crianzapp.application.content.editorial import EditorialTx, Recurso, VersionEditorial
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.domain.content.editorial import ROLES_EDITORIALES
from crianzapp.domain.content.modelo import (
    ContentItem,
    ContentVersion,
    Estado,
    Principio,
    bloque_a_dict,
    bloque_desde_dict,
)
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar
from crianzapp.infrastructure.db.identidad import sesion_vigente

_VERSION = """
    SELECT i.id AS item_id, i.slug, i.principle, i.position,
           v.id, v.number, v.status, v.title, v.description, v.minutes, v.blocks, v.published_at,
           v.author_id, v.review_note
    FROM content_version v JOIN content_item i ON i.id = v.item_id
"""


def _version(fila: Any) -> ContentVersion:
    return ContentVersion(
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


def _editorial(fila: Any) -> VersionEditorial:
    item = ContentItem(fila.item_id, fila.slug, Principio(fila.principle), fila.position)
    return VersionEditorial(item, _version(fila), fila.author_id, fila.review_note)


class EditorialPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def transaction(self) -> Iterator[EditorialTx]:
        with self.engine.begin() as conn:
            yield TransaccionEditorial(conn)

    def versiones(self) -> Sequence[VersionEditorial]:
        with self.engine.connect() as conn:
            filas = conn.execute(text(f"{_VERSION} ORDER BY i.principle, i.position, i.slug, v.number DESC")).all()
        return [_editorial(f) for f in filas]


class TransaccionEditorial:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def roles(self, session: SesionAutorizada) -> frozenset[Rol] | None:
        cuenta = self.conn.execute(
            text("SELECT id FROM identity_account WHERE id = :a AND active AND verified_at IS NOT NULL FOR SHARE"),
            {"a": session.account_id},
        ).scalar_one_or_none()
        if cuenta is None or not sesion_vigente(self.conn, session):
            return None
        filas = self.conn.execute(
            text("""
            SELECT role FROM role_grant
            WHERE account_id = :a AND participant_id IS NULL AND revoked_at IS NULL
              AND starts_at <= statement_timestamp() AND (ends_at IS NULL OR ends_at > statement_timestamp())
              AND role = ANY(:roles)
            """),
            {"a": session.account_id, "roles": [r.value for r in ROLES_EDITORIALES]},
        ).scalars()
        return frozenset(Rol(r) for r in filas)

    def bloquear_item(self, item: UUID) -> None:
        # Candado consultivo por ítem: serializa publicaciones y ediciones sin dar UPDATE a la app.
        self.conn.execute(text("SELECT pg_advisory_xact_lock(1395866628, hashtext(CAST(:i AS text)))"), {"i": item})

    def item_por_slug(self, slug: str) -> ContentItem | None:
        fila = self.conn.execute(
            text("SELECT id, slug, principle, position FROM content_item WHERE slug = :s"), {"s": slug}
        ).one_or_none()
        return ContentItem(fila.id, fila.slug, Principio(fila.principle), fila.position) if fila else None

    def crear_item(self, item: ContentItem) -> None:
        self.conn.execute(
            text("INSERT INTO content_item (id, slug, principle, position) VALUES (:i, :s, :p, :o)"),
            {"i": item.id, "s": item.slug, "p": item.principio.value, "o": item.orden},
        )

    def version(self, version: UUID) -> VersionEditorial | None:
        fila = self.conn.execute(text(f"{_VERSION} WHERE v.id = :v"), {"v": version}).one_or_none()
        return _editorial(fila) if fila else None

    def ultima_version(self, item: UUID) -> ContentVersion | None:
        fila = self.conn.execute(
            text(f"{_VERSION} WHERE v.item_id = :i ORDER BY v.number DESC LIMIT 1"), {"i": item}
        ).one_or_none()
        return _version(fila) if fila else None

    def publicada(self, item: UUID) -> ContentVersion | None:
        fila = self.conn.execute(
            text(f"{_VERSION} WHERE v.item_id = :i AND v.status = 'publicada'"), {"i": item}
        ).one_or_none()
        return _version(fila) if fila else None

    def insertar_version(self, version: ContentVersion, autor: UUID) -> None:
        self.conn.execute(
            text("""
            INSERT INTO content_version (id, item_id, number, status, title, description, minutes, blocks, author_id)
            VALUES (:id, :item, :n, 'borrador', :t, :d, :m, CAST(:b AS jsonb), :autor)
            """),
            {
                "id": version.id,
                "item": version.item_id,
                "n": version.numero,
                "t": version.titulo,
                "d": version.descripcion,
                "m": version.minutos,
                "b": json.dumps([bloque_a_dict(b) for b in version.bloques]),
                "autor": autor,
            },
        )

    def actualizar_contenido(self, version: ContentVersion) -> None:
        self.conn.execute(
            text("""
            UPDATE content_version SET title = :t, description = :d, minutes = :m, blocks = CAST(:b AS jsonb),
                   updated_at = clock_timestamp()
            WHERE id = :id AND status = 'borrador'
            """),
            {
                "id": version.id,
                "t": version.titulo,
                "d": version.descripcion,
                "m": version.minutos,
                "b": json.dumps([bloque_a_dict(b) for b in version.bloques]),
            },
        )

    def cambiar_estado(self, version: UUID, estado: Estado, nota: str | None) -> None:
        self.conn.execute(
            text("""
            UPDATE content_version SET status = CAST(:e AS text), review_note = :nota, updated_at = clock_timestamp(),
                   published_at = CASE WHEN CAST(:e AS text) = 'publicada' THEN clock_timestamp() ELSE published_at END
            WHERE id = :v
            """),
            {"v": version, "e": estado.value, "nota": nota},
        )

    def transicion(
        self, version: UUID, accion: str, desde: Estado | None, hacia: Estado, actor: UUID, rol: Rol, nota: str | None
    ) -> None:
        self.conn.execute(
            text("""
            INSERT INTO content_transition
              (id, version_id, action, from_status, to_status, actor_id, effective_role, note)
            VALUES (:id, :v, :a, :desde, :hacia, :actor, :rol, :nota)
            """),
            {
                "id": uuid4(),
                "v": version,
                "a": accion,
                "desde": desde.value if desde else None,
                "hacia": hacia.value,
                "actor": actor,
                "rol": rol.value,
                "nota": nota,
            },
        )

    def guardar_recurso(self, recurso: Recurso, actor: UUID) -> None:
        self.conn.execute(
            text("""
            INSERT INTO content_asset (id, storage_key, sha256, media_type, size_bytes, display_name, uploaded_by)
            VALUES (:id, :clave, :sha, :tipo, :bytes, :nombre, :actor)
            """),
            {
                "id": recurso.id,
                "clave": recurso.clave,
                "sha": recurso.sha256,
                "tipo": recurso.tipo,
                "bytes": recurso.bytes,
                "nombre": recurso.nombre,
                "actor": actor,
            },
        )

    def recurso(self, recurso: UUID) -> Recurso | None:
        fila = self.conn.execute(
            text("""
            SELECT id, storage_key, media_type, size_bytes, sha256, display_name FROM content_asset WHERE id = :id
            """),
            {"id": recurso},
        ).one_or_none()
        if fila is None:
            return None
        return Recurso(fila.id, fila.storage_key, fila.media_type, fila.size_bytes, fila.sha256, fila.display_name)

    def audit(self, event: Evento) -> None:
        insertar(self.conn, event)


def recurso_publico(engine: Engine, recurso: UUID) -> tuple[Recurso, bool] | None:
    """Metadatos del recurso y si lo usa alguna versión publicada (lo que puede descargar un cuidador)."""
    with engine.connect() as conn:
        fila = conn.execute(
            text("""
            SELECT a.id, a.storage_key, a.media_type, a.size_bytes, a.sha256, a.display_name,
                   EXISTS (
                     SELECT 1 FROM content_version v, jsonb_array_elements(v.blocks) b
                     WHERE v.status = 'publicada' AND b->>'recurso' LIKE 'archivos/' || a.id::text || '.%'
                   ) AS publicado
            FROM content_asset a WHERE a.id = :id
            """),
            {"id": recurso},
        ).one_or_none()
    if fila is None:
        return None
    recurso_ = Recurso(fila.id, fila.storage_key, fila.media_type, fila.size_bytes, fila.sha256, fila.display_name)
    return recurso_, bool(fila.publicado)
