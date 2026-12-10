"""Adaptador de `OperadorEstudio`: llama las funciones SECURITY DEFINER de la migración 0008.

Se usa con la conexión del rol `crianzapp_operador` (solo EXECUTE). Los errores de las
funciones llegan como `crianzapp:<código>` y se traducen a `OperacionRechazada`.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from crianzapp.application.authorization.inscripcion import Inscripcion, OperacionRechazada, Rechazo
from crianzapp.config import ZONA_POR_DEFECTO

_PREFIJO = "crianzapp:"


class OperadorPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def cuenta(self, email: str, operador: UUID, estudio: UUID, correlacion: UUID) -> UUID:
        cuenta = self._uno(
            "SELECT study_account_id(:actor, :estudio, :email, :correlacion)",
            actor=operador,
            estudio=estudio,
            email=email,
            correlacion=correlacion,
        )
        if cuenta is None:
            raise OperacionRechazada(Rechazo.CUENTA_INEXISTENTE)
        return UUID(str(cuenta))

    def inscribir(self, operador: UUID, cuenta: UUID, cohorte: UUID, request: UUID) -> Inscripcion:
        fila = self._fila(
            "SELECT participant, created FROM study_enroll(:op, :cuenta, :cohorte, :req)",
            op=operador,
            cuenta=cuenta,
            cohorte=cohorte,
            req=request,
        )
        return Inscripcion(UUID(str(fila.participant)), bool(fila.created))

    def senales_inactividad(self, operador: UUID, estudio: UUID, request: UUID, zona: str = ZONA_POR_DEFECTO) -> int:
        return int(
            self._uno(
                "SELECT study_signal_inactivity(:op, :e, :r, :zona)", op=operador, e=estudio, r=request, zona=zona
            )
        )

    def retirar(self, operador: UUID, participante: UUID, request: UUID) -> bool:
        return bool(self._uno("SELECT study_withdraw(:op, :p, :req)", op=operador, p=participante, req=request))

    def trasladar(self, operador: UUID, participante: UUID, cohorte: UUID, request: UUID) -> bool:
        return bool(
            self._uno("SELECT study_transfer(:op, :p, :c, :req)", op=operador, p=participante, c=cohorte, req=request)
        )

    def asignar_facilitador(
        self, operador: UUID, facilitador: UUID, cohorte: UUID, participante: UUID | None, request: UUID
    ) -> UUID:
        grant = self._uno(
            "SELECT study_assign_facilitator(:op, :f, :c, CAST(:p AS uuid), :req)",
            op=operador,
            f=facilitador,
            c=cohorte,
            p=participante,
            req=request,
        )
        return UUID(str(grant))

    def revocar_grant(self, operador: UUID, grant: UUID, request: UUID) -> bool:
        return bool(self._uno("SELECT study_revoke_grant(:op, :g, :req)", op=operador, g=grant, req=request))

    def _uno(self, sql: str, **params: Any) -> Any:
        return self._fila(sql, **params)[0]

    def _fila(self, sql: str, **params: Any) -> Any:
        try:
            with self.engine.begin() as conn:
                return conn.execute(text(sql), params).one()
        except DBAPIError as error:
            raise _traducir(error) from None


def _traducir(error: DBAPIError) -> Exception:
    mensaje = str((getattr(error.orig, "diag", None) and error.orig.diag.message_primary) or "")  # type: ignore[union-attr]
    if mensaje.startswith(_PREFIJO):
        try:
            return OperacionRechazada(Rechazo(mensaje.removeprefix(_PREFIJO)))
        except ValueError:
            pass
    return error
