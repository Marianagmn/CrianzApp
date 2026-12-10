"""Prácticas guionizadas con estado acotado y reintentos de turnos (S11)."""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE simulator_practice (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            session_digest char(64) NOT NULL REFERENCES identity_session (digest) ON DELETE CASCADE,
            scenario varchar(80) NOT NULL,
            revision varchar(80) NOT NULL,
            state text NOT NULL DEFAULT 'desregulado' CHECK (state IN ('desregulado', 'calmandose', 'regulado')),
            turn_count smallint NOT NULL DEFAULT 0 CHECK (turn_count BETWEEN 0 AND 6),
            finished boolean NOT NULL DEFAULT false,
            scores smallint[] NOT NULL DEFAULT '{}',
            expires_at timestamptz NOT NULL,
            CHECK (cardinality(scores) = turn_count),
            UNIQUE (session_digest, scenario)
        )
        """)
    op.execute("""
        CREATE TABLE simulator_replay (
            practice_id uuid NOT NULL REFERENCES simulator_practice (id) ON DELETE CASCADE,
            request_id uuid NOT NULL,
            turn_number smallint NOT NULL CHECK (turn_number BETWEEN 1 AND 6),
            fingerprint bytea NOT NULL CHECK (octet_length(fingerprint) = 32),
            response jsonb NOT NULL CHECK (jsonb_typeof(response) = 'object' AND octet_length(response::text) <= 16384),
            PRIMARY KEY (practice_id, request_id),
            UNIQUE (practice_id, turn_number)
        )
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT, INSERT, DELETE ON simulator_practice TO crianzapp_app;
            GRANT UPDATE (state, turn_count, finished, scores, expires_at) ON simulator_practice TO crianzapp_app;
            GRANT SELECT, INSERT ON simulator_replay TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TABLE simulator_replay, simulator_practice")
