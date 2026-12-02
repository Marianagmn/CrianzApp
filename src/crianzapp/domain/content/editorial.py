"""Flujo editorial de RF-17: quién puede mover una versión de un estado a otro.

    borrador ──enviar──▶ en_revision ──aprobar──▶ aprobada ──publicar──▶ publicada ──retirar──▶ retirada
        ▲                    │
        └─solicitar_cambios──┘

- Autor (`content_editor`): crea ítems y borradores, edita solo borradores y los envía.
- Revisor (`content_reviewer`): solicita cambios o aprueba. **Nunca aprueba lo que él mismo
  escribió** (separación de funciones).
- Publicador (`content_publisher`): publica una versión aprobada que cumple
  `problemas_para_publicar()` y retira la publicada. Publicar una versión nueva retira la anterior.

Las versiones aprobadas, publicadas y retiradas son inmutables; un cambio exige otra versión.
Este módulo solo decide: la persistencia, el bloqueo y la auditoría están en la aplicación.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from crianzapp.domain.authorization.modelo import Rol
from crianzapp.domain.content.modelo import Estado


class Accion(StrEnum):
    ENVIAR = "enviar"
    SOLICITAR_CAMBIOS = "solicitar_cambios"
    APROBAR = "aprobar"
    PUBLICAR = "publicar"
    RETIRAR = "retirar"


@dataclass(frozen=True)
class Regla:
    desde: Estado
    hacia: Estado
    rol: Rol


REGLAS: dict[Accion, Regla] = {
    Accion.ENVIAR: Regla(Estado.BORRADOR, Estado.EN_REVISION, Rol.CONTENT_EDITOR),
    Accion.SOLICITAR_CAMBIOS: Regla(Estado.EN_REVISION, Estado.BORRADOR, Rol.CONTENT_REVIEWER),
    Accion.APROBAR: Regla(Estado.EN_REVISION, Estado.APROBADA, Rol.CONTENT_REVIEWER),
    Accion.PUBLICAR: Regla(Estado.APROBADA, Estado.PUBLICADA, Rol.CONTENT_PUBLISHER),
    Accion.RETIRAR: Regla(Estado.PUBLICADA, Estado.RETIRADA, Rol.CONTENT_PUBLISHER),
}
ROLES_EDITORIALES = frozenset({Rol.CONTENT_EDITOR, Rol.CONTENT_REVIEWER, Rol.CONTENT_PUBLISHER})


class TransicionInvalida(Exception):
    """El estado actual no admite la acción (409)."""


class SinPermisoEditorial(Exception):
    """La cuenta no tiene el rol o la separación de funciones lo impide (403)."""


def autorizar(accion: Accion, estado: Estado, roles: frozenset[Rol], actor: UUID, autor: UUID | None) -> Regla:
    regla = REGLAS[accion]
    if regla.rol not in roles:
        raise SinPermisoEditorial(f"{accion.value} exige {regla.rol.value}")
    if accion in (Accion.APROBAR, Accion.SOLICITAR_CAMBIOS) and autor == actor:
        raise SinPermisoEditorial("el autor no revisa su propia versión")
    if estado is not regla.desde:
        raise TransicionInvalida(f"{accion.value} no aplica a una versión {estado.value}")
    return regla


def editable(estado: Estado) -> bool:
    return estado is Estado.BORRADOR
