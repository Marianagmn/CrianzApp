"""Casos de uso del estudio con comprobación de alcance dentro de la transacción."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto
from crianzapp.application.authorization.onboarding import Esquema, EsquemaNoDisponible, Respuestas
from crianzapp.domain.authorization.modelo import Grant, Permiso, Recurso, Rol, evaluar


class AccesoDenegado(Exception):
    pass


@dataclass(frozen=True)
class Solicitud:
    actor: UUID
    request_id: UUID
    target: UUID | None = None


class EstudioTx(Protocol):
    def resource(self, actor: UUID, target: UUID | None, synthetic: bool, lock: bool) -> Recurso | None: ...
    def grants(self, actor: UUID, scope: Recurso) -> list[Grant]: ...
    def onboarding(self, participant: UUID) -> Respuestas | None: ...
    def guardar(self, participant: UUID, version: str, answers: dict[str, str]) -> None: ...
    def audit(self, event: Evento) -> None: ...


class EstudioStore(Protocol):
    def transaction(self) -> AbstractContextManager[EstudioTx]: ...
    def denied(self, event: Evento) -> None: ...


@dataclass(frozen=True)
class SesionPrograma:
    id: UUID
    number: int


class CatalogoPrograma(Protocol):
    def sesiones(self, study: UUID, cohort: UUID) -> Sequence[SesionPrograma]: ...


class SeguridadEstudio:
    def __init__(self, store: EstudioStore, schema: Esquema | None, *, synthetic: bool) -> None:
        self.store = store
        self.schema = schema
        self.synthetic = synthetic

    def autorizar(self, solicitud: Solicitud, permission: Permiso) -> None:
        try:
            with self.store.transaction() as tx:
                self._autorizar(tx, solicitud, permission)
        except AccesoDenegado:
            self.denegar(solicitud, permission)
            raise

    def ver_participante(self, solicitud: Solicitud) -> Recurso:
        return self._ejecutar(solicitud, Permiso.PARTICIPANT_READ, _devolver_recurso)

    def ver_sesiones(self, solicitud: Solicitud, catalogo: CatalogoPrograma) -> Sequence[SesionPrograma]:
        def listar(_tx: EstudioTx, resource: Recurso) -> Sequence[SesionPrograma]:
            return catalogo.sesiones(resource.scope.study_id, resource.scope.cohort_id)

        return self._ejecutar(solicitud, Permiso.PROGRAM_SESSIONS_READ, listar)

    def ver_onboarding(self, solicitud: Solicitud) -> Respuestas | None:
        def read(tx: EstudioTx, resource: Recurso) -> Respuestas | None:
            return tx.onboarding(resource.scope.participant_id)

        return self._ejecutar(solicitud, Permiso.ONBOARDING_READ, read)

    def guardar_onboarding(self, solicitud: Solicitud, version: str, answers: Mapping[str, object]) -> None:
        def write(tx: EstudioTx, resource: Recurso) -> None:
            if self.schema is None or (self.schema.draft and not self.synthetic):
                raise EsquemaNoDisponible
            validated = self.schema.validar(version, answers)
            tx.guardar(resource.scope.participant_id, self.schema.version, validated)

        self._ejecutar(solicitud, Permiso.ONBOARDING_WRITE, write)

    def _ejecutar[T](
        self,
        solicitud: Solicitud,
        permission: Permiso,
        operacion: Operacion[T],
    ) -> T:
        try:
            with self.store.transaction() as tx:
                resource, role = self._autorizar(tx, solicitud, permission)
                result = operacion(tx, resource)
                tx.audit(
                    Evento(
                        Accion(permission.value),
                        Objeto.PARTICIPANT,
                        solicitud.actor,
                        solicitud.request_id,
                        resource.scope.participant_id,
                        role.value,
                    )
                )
                return result
        except AccesoDenegado:
            self.denegar(solicitud, permission)
            raise

    def _autorizar(self, tx: EstudioTx, solicitud: Solicitud, permission: Permiso) -> tuple[Recurso, Rol]:
        if self.synthetic:
            resource = tx.resource(solicitud.actor, solicitud.target, self.synthetic, lock=True)
            if resource is not None:
                role = evaluar(
                    solicitud.actor, permission, resource, tx.grants(solicitud.actor, resource), datetime.now(UTC)
                )
                if role is not None:
                    return resource, role
        raise AccesoDenegado

    def denegar(self, solicitud: Solicitud, permission: Permiso) -> None:
        self.store.denied(
            Evento(
                Accion(permission.value),
                Objeto.PARTICIPANT,
                solicitud.actor,
                solicitud.request_id,
                reason=Motivo.OUT_OF_SCOPE,
            )
        )


class Operacion[T](Protocol):
    def __call__(self, tx: EstudioTx, resource: Recurso, /) -> T: ...


def _devolver_recurso(_tx: EstudioTx, resource: Recurso) -> Recurso:
    return resource
