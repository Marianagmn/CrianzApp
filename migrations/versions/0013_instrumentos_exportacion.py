"""Programación, respuestas versionadas y permisos de exportación RF-16 (S10)."""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE instrument_version (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            code varchar(31) NOT NULL CHECK (code ~ '^[a-z][a-z0-9_]{1,30}$'),
            version varchar(40) NOT NULL,
            definition jsonb NOT NULL CHECK (jsonb_typeof(definition) = 'object'),
            UNIQUE (code, version),
            UNIQUE (id, code)
        )
        """)
    op.execute("""
        CREATE TABLE instrument_schedule (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            code varchar(31) NOT NULL,
            instrument_version_id uuid NOT NULL,
            phase text NOT NULL CHECK (phase IN ('pre', 'post', 'seguimiento')),
            opens_at timestamptz NOT NULL,
            closes_at timestamptz NOT NULL,
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            FOREIGN KEY (instrument_version_id, code) REFERENCES instrument_version (id, code),
            CHECK (closes_at > opens_at),
            UNIQUE (cohort_id, code, phase)
        )
        """)
    op.execute("""
        CREATE TABLE instrument_response (
            schedule_id uuid NOT NULL REFERENCES instrument_schedule (id),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            request_key uuid NOT NULL,
            answers jsonb NOT NULL CHECK (jsonb_typeof(answers) = 'object'),
            total numeric(8,2) NOT NULL,
            subscales jsonb NOT NULL CHECK (jsonb_typeof(subscales) = 'object'),
            submitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (schedule_id, participant_id),
            UNIQUE (participant_id, request_key)
        )
        """)
    op.execute("""
        CREATE TABLE research_export (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            researcher_id uuid NOT NULL REFERENCES identity_account (id),
            study_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz,
            CHECK (expires_at > created_at),
            CHECK (revoked_at IS NULL OR revoked_at >= created_at)
        )
        """)
    op.execute("CREATE INDEX ix_export_owner ON research_export (researcher_id, study_id)")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT ON instrument_version, instrument_schedule TO crianzapp_app;
            GRANT SELECT, INSERT ON instrument_response, research_export TO crianzapp_app;
            GRANT UPDATE (revoked_at) ON research_export TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TABLE research_export, instrument_response, instrument_schedule, instrument_version")
