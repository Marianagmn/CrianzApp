"""Muro seudonimizado con premoderación y preguntas semanales (S13)."""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE wall_post (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            kind text NOT NULL CHECK (kind IN ('historia', 'victoria', 'respuesta')),
            body varchar(500) NOT NULL,
            anonymous boolean NOT NULL,
            alias varchar(30),
            status text NOT NULL DEFAULT 'pendiente'
                CHECK (status IN ('pendiente', 'aprobada', 'rechazada', 'oculta')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            CHECK (anonymous = (alias IS NULL))
        )
        """)
    op.execute("CREATE INDEX ix_wall_scope ON wall_post (cohort_id, status, created_at)")
    op.execute("""
        CREATE TABLE wall_reaction (
            post_id uuid NOT NULL REFERENCES wall_post (id),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            kind text NOT NULL CHECK (kind IN ('apoyo', 'identifica', 'gracias')),
            PRIMARY KEY (post_id, participant_id, kind)
        )
        """)
    op.execute("""
        CREATE TABLE wall_report (
            post_id uuid NOT NULL REFERENCES wall_post (id),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            reported_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (post_id, participant_id)
        )
        """)
    op.execute("""
        CREATE TABLE wall_block (
            cohort_id uuid NOT NULL REFERENCES program_cohort (id),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            blocked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (cohort_id, participant_id)
        )
        """)
    op.execute("""
        CREATE TABLE wall_question (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            cohort_id uuid NOT NULL REFERENCES program_cohort (id),
            week_start date NOT NULL CHECK (extract(isodow FROM week_start) = 1),
            body varchar(500) NOT NULL,
            UNIQUE (cohort_id, week_start)
        )
        """)
    op.execute("""
        CREATE FUNCTION wall_service_active(subject uuid, cohort uuid, synthetic boolean) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
            SELECT EXISTS (
                SELECT 1 FROM public.study_participant p
                JOIN public.identity_study_link l ON l.participant_id = p.id
                JOIN public.identity_account a ON a.id = l.account_id AND a.active AND a.verified_at IS NOT NULL
                JOIN public.consent_version v ON v.purpose = 'service' AND v.current_version
                CROSS JOIN LATERAL (
                    SELECT version, accepted FROM public.consent_record
                    WHERE account_id = a.id AND purpose = 'service' ORDER BY position DESC LIMIT 1
                ) r
                WHERE p.id = subject AND p.active AND p.cohort_id = cohort
                 AND (synthetic OR NOT v.draft) AND r.version = v.version AND r.accepted
            )
        $$
        """)
    op.execute("REVOKE ALL ON FUNCTION wall_service_active(uuid, uuid, boolean) FROM PUBLIC")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT, INSERT ON wall_post, wall_reaction, wall_report, wall_block, wall_question TO crianzapp_app;
            GRANT UPDATE (status) ON wall_post TO crianzapp_app;
            GRANT EXECUTE ON FUNCTION wall_service_active(uuid, uuid, boolean) TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP FUNCTION wall_service_active(uuid, uuid, boolean)")
    op.execute("DROP TABLE wall_question, wall_block, wall_report, wall_reaction, wall_post")
