"""Persistencia de auditoría con escritura en la transacción indicada."""

from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Motivo, Objeto


def insertar(conn: Connection, event: Evento) -> None:
    conn.execute(
        text("""
            INSERT INTO audit_event (id, actor_id, effective_role, action, object_kind,
                                     object_id, outcome, request_id, reason_code)
            VALUES (:id, :actor, :role, :action, :kind, :object_id, :outcome, :request_id, :reason)
        """),
        {
            "id": uuid4(),
            "actor": event.actor,
            "role": event.effective_role,
            "action": event.action.value,
            "kind": event.object_kind.value,
            "object_id": event.object_id,
            "outcome": "denied" if event.reason else "success",
            "request_id": event.request_id,
            "reason": event.reason.value if event.reason else None,
        },
    )


class AuditoriaPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def denegacion(self, action: Accion, kind: Objeto, actor: UUID | None, request: UUID, reason: Motivo) -> None:
        with self.engine.begin() as conn:
            insertar(conn, Evento(action, kind, actor, request, reason=reason))
