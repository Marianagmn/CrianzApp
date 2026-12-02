"""Registro de `AssistantTurn` en PostgreSQL (implementa `RegistroTurnos`)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Engine, text

from crianzapp.application.assistant.chat import AssistantTurn

TOOLS_CONOCIDAS = frozenset({"buscar_en_base", "buscar_en_web", "generar_referencia_apa"})


class TurnosPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def registrar(self, account: UUID, turno: AssistantTurn) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("""
                INSERT INTO assistant_turn
                    (account_id, mode, tools, principle, abstained, escalated, llm_calls, tokens, latency_ms)
                VALUES (:account, :mode, :tools, :principle, :abstained, :escalated, :llm_calls, :tokens, :latency)
                """),
                {
                    "account": account,
                    "mode": turno.modo,
                    # Solo nombres conocidos: un nombre inventado por el modelo no entra a la BD.
                    "tools": [t for t in turno.tools if t in TOOLS_CONOCIDAS],
                    "principle": turno.principio,
                    "abstained": turno.abstencion,
                    "escalated": turno.escalado,
                    "llm_calls": min(turno.llamadas_llm, 20),
                    "tokens": turno.tokens,
                    "latency": turno.latencia_ms,
                },
            )
