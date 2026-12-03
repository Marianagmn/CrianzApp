"""Retos diarios, intentos y premios individuales del gimnasio (S12)."""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE gym_challenge (
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            local_day date NOT NULL,
            bank_version varchar(80) NOT NULL,
            item_definition jsonb NOT NULL CHECK (jsonb_typeof(item_definition) = 'object'),
            possibilities jsonb NOT NULL CHECK (jsonb_typeof(possibilities) = 'object'),
            PRIMARY KEY (participant_id, local_day)
        )
        """)
    op.execute("""
        CREATE TABLE gym_attempt (
            participant_id uuid NOT NULL,
            local_day date NOT NULL,
            principle text NOT NULL CHECK (principle IN ('conexion', 'empoderamiento', 'correccion')),
            submitted jsonb NOT NULL CHECK (jsonb_typeof(submitted) IN ('boolean', 'string')),
            feedback jsonb NOT NULL CHECK (jsonb_typeof(feedback) = 'object'),
            PRIMARY KEY (participant_id, local_day),
            FOREIGN KEY (participant_id, local_day) REFERENCES gym_challenge (participant_id, local_day)
        )
        """)
    op.execute("""
        CREATE TABLE gym_badge (
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            code varchar(40) NOT NULL,
            granted_on date NOT NULL,
            PRIMARY KEY (participant_id, code)
        )
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT, INSERT ON gym_challenge, gym_attempt, gym_badge TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TABLE gym_badge, gym_attempt, gym_challenge")
