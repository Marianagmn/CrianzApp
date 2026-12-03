"""Inscripción, retiro, traslado y asignaciones del estudio (operador, D1–D6).

Las operaciones no las ejecuta la app web: las llama un operador del estudio con
credenciales propias (`crianzapp_operador`), que solo puede ejecutar las funciones
de la migración 0008. Cada operación es atómica en PostgreSQL, idempotente y queda
auditada a nombre de la cuenta del operador, que necesita un grant `study_operator`.
Propuesta revisable: docs/seguridad/inscripcion-participantes.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class Rechazo(StrEnum):
    COHORTE_INEXISTENTE = "cohorte_inexistente"
    COHORTE_DE_OTRO_ESTUDIO = "cohorte_de_otro_estudio"
    OPERADOR_NO_AUTORIZADO = "operador_no_autorizado"
    CUENTA_NO_ELEGIBLE = "cuenta_no_elegible"
    CUENTA_INEXISTENTE = "cuenta_inexistente"
    CUENTA_DEL_EQUIPO = "cuenta_del_equipo"
    CUENTA_PARTICIPANTE = "cuenta_participante"
    YA_INSCRITA = "ya_inscrita"
    PARTICIPANTE_INEXISTENTE = "participante_inexistente"
    PARTICIPANTE_RETIRADO = "participante_retirado"
    PARTICIPANTE_FUERA_DE_COHORTE = "participante_fuera_de_cohorte"
    GRANT_INEXISTENTE = "grant_inexistente"
    GRANT_NO_REVOCABLE = "grant_no_revocable"


class OperacionRechazada(Exception):
    def __init__(self, motivo: Rechazo) -> None:
        self.motivo = motivo
        super().__init__(motivo.value)


@dataclass(frozen=True)
class Inscripcion:
    participant_id: UUID
    creada: bool  # False si la cuenta ya estaba inscrita en esa cohorte (idempotente)


class OperadorEstudio(Protocol):
    def cuenta(self, email: str) -> UUID: ...
    def inscribir(self, operador: UUID, cuenta: UUID, cohorte: UUID, request: UUID) -> Inscripcion: ...
    def retirar(self, operador: UUID, participante: UUID, request: UUID) -> bool: ...
    def trasladar(self, operador: UUID, participante: UUID, cohorte: UUID, request: UUID) -> bool: ...
    def asignar_facilitador(
        self, operador: UUID, facilitador: UUID, cohorte: UUID, participante: UUID | None, request: UUID
    ) -> UUID: ...
    def revocar_grant(self, operador: UUID, grant: UUID, request: UUID) -> bool: ...
