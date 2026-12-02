"""Biblioteca del cuidador: solo contenido publicado, por principio, y marcar como completado."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from crianzapp.domain.content.modelo import Modulo, Principio


class ModuloNoDisponible(Exception):
    """El módulo no existe, no está publicado o se retiró. Se responde 404 en todos los casos."""


class RepositorioContenido(Protocol):
    def publicados(self, principio: Principio | None = None) -> Sequence[Modulo]: ...

    def publicado(self, slug: str) -> Modulo | None: ...

    def completados(self, account: UUID) -> frozenset[UUID]: ...

    def marcar_completado(self, account: UUID, item: UUID, version: UUID) -> None: ...


class Biblioteca:
    def __init__(self, repositorio: RepositorioContenido) -> None:
        self.repositorio = repositorio

    def por_principio(self, principio: Principio) -> Sequence[Modulo]:
        return self.repositorio.publicados(principio)

    def todos(self) -> Sequence[Modulo]:
        return self.repositorio.publicados()

    def modulo(self, slug: str) -> Modulo:
        modulo = self.repositorio.publicado(slug)
        if modulo is None:
            raise ModuloNoDisponible
        return modulo

    def completados(self, account: UUID) -> frozenset[UUID]:
        return self.repositorio.completados(account)

    def completar(self, account: UUID, slug: str) -> None:
        """Idempotente: marcar dos veces deja una sola marca (la de la versión que se leyó primero)."""
        modulo = self.modulo(slug)
        self.repositorio.marcar_completado(account, modulo.item.id, modulo.version.id)
