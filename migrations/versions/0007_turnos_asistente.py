"""AssistantTurn: metadatos de uso del asistente, sin texto (S6, RC-22, ADR-005).

No hay ninguna columna para la pregunta, la respuesta, los argumentos de las
tools ni las fuentes. La app solo inserta; leer es para el dashboard (S8),
con el rol y el agregado que defina Julián.
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE assistant_turn (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES identity_account(id) ON DELETE CASCADE,
            occurred_at timestamptz NOT NULL DEFAULT now(),
            mode text NOT NULL CHECK (mode IN ('agent', 'no_evidence', 'safety', 'no_llm')),
            tools text[] NOT NULL DEFAULT '{}'
                CHECK (tools <@ ARRAY['buscar_en_base', 'buscar_en_web', 'generar_referencia_apa']::text[]),
            principle text CHECK (principle IN ('conexion', 'empoderamiento', 'correccion')),
            abstained boolean NOT NULL,
            escalated boolean NOT NULL,
            llm_calls smallint NOT NULL CHECK (llm_calls BETWEEN 0 AND 20),
            tokens integer NOT NULL CHECK (tokens >= 0),
            latency_ms integer NOT NULL CHECK (latency_ms >= 0)
        )
        """)
    op.execute("CREATE INDEX ix_assistant_turn_account_time ON assistant_turn (account_id, occurred_at)")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON assistant_turn FROM crianzapp_app;
            GRANT INSERT ON assistant_turn TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("DROP TABLE assistant_turn")
