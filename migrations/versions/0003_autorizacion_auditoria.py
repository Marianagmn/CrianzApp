"""Autorización, enlace restringido, onboarding y auditoría de seguridad (S4)."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE study_participant (
            id uuid PRIMARY KEY,
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            active boolean NOT NULL DEFAULT true,
            UNIQUE (id, study_id, cohort_id)
        )
        """)
    op.execute("CREATE INDEX ix_participant_scope ON study_participant (study_id, cohort_id)")
    op.execute("""
        CREATE TABLE identity_study_link (
            account_id uuid PRIMARY KEY REFERENCES identity_account(id),
            participant_id uuid NOT NULL UNIQUE REFERENCES study_participant(id),
            linked_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
        """)
    op.execute("""
        CREATE TABLE role_grant (
            id uuid PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES identity_account(id),
            role text NOT NULL,
            study_id uuid,
            cohort_id uuid,
            participant_id uuid,
            starts_at timestamptz NOT NULL,
            ends_at timestamptz,
            revoked_at timestamptz,
            reason_code text NOT NULL CHECK (reason_code IN ('enrollment', 'assignment', 'protocol', 'operations')),
            CHECK (ends_at IS NULL OR ends_at > starts_at),
            CHECK (cohort_id IS NULL OR study_id IS NOT NULL),
            CHECK (participant_id IS NULL OR cohort_id IS NOT NULL),
            CHECK (
                (role IN ('caregiver', 'facilitator') AND participant_id IS NOT NULL)
                OR (role = 'researcher' AND study_id IS NOT NULL AND participant_id IS NULL)
                OR (role IN ('technical_admin', 'content_editor') AND participant_id IS NULL)
            ),
            FOREIGN KEY (participant_id, study_id, cohort_id)
              REFERENCES study_participant(id, study_id, cohort_id)
        )
        """)
    op.execute("CREATE INDEX ix_grant_actor ON role_grant (account_id, role) WHERE revoked_at IS NULL")
    op.execute("""
        CREATE TABLE study_onboarding (
            participant_id uuid PRIMARY KEY REFERENCES study_participant(id),
            schema_version varchar(40) NOT NULL,
            answers jsonb NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (jsonb_typeof(answers) = 'object'),
            CHECK (octet_length(answers::text) <= 4096)
        )
        """)
    op.execute("""
        CREATE TABLE audit_event (
            id uuid PRIMARY KEY,
            actor_id uuid REFERENCES identity_account(id),
            effective_role varchar(24),
            action varchar(40) NOT NULL,
            object_kind varchar(24) NOT NULL,
            object_id uuid,
            outcome text NOT NULL CHECK (outcome IN ('success', 'denied')),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            request_id uuid NOT NULL,
            reason_code varchar(32)
        )
        """)
    op.execute("CREATE INDEX ix_audit_request ON audit_event (request_id)")
    op.execute("CREATE INDEX ix_audit_occurred ON audit_event (occurred_at)")
    # La aplicación solo resuelve titularidad por cuenta y recibe señales de consentimiento.
    # Los dos SQL usan nombres totalmente cualificados y un search_path cerrado.
    op.execute("""
        CREATE FUNCTION study_own_participant(subject uuid) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
          SELECT participant_id FROM public.identity_study_link WHERE account_id = subject
        $$
        """)
    op.execute("""
        CREATE FUNCTION study_facilitator_consent(subject uuid, target uuid, synthetic boolean) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
          SELECT count(DISTINCT v.purpose) = 2
          FROM public.identity_study_link l
          JOIN public.identity_account a ON a.id = l.account_id AND a.active AND a.verified_at IS NOT NULL
          JOIN public.role_grant g ON g.participant_id = l.participant_id
            AND g.account_id = subject AND g.role = 'facilitator' AND g.revoked_at IS NULL
            AND g.starts_at <= statement_timestamp()
            AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
          CROSS JOIN public.consent_version v
          JOIN LATERAL (
              SELECT r.version, r.accepted FROM public.consent_record r
              WHERE r.account_id = l.account_id AND r.purpose = v.purpose
              ORDER BY r.position DESC LIMIT 1
          ) last ON last.version = v.version AND last.accepted
          WHERE l.participant_id = target AND v.current_version AND (synthetic OR NOT v.draft)
            AND v.purpose IN ('service', 'research')
        $$
        """)
    op.execute("REVOKE ALL ON FUNCTION study_own_participant(uuid) FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION study_facilitator_consent(uuid, uuid, boolean) FROM PUBLIC")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON study_participant, identity_study_link, role_grant, study_onboarding, audit_event
              FROM crianzapp_app;
            GRANT SELECT ON study_participant, role_grant TO crianzapp_app;
            GRANT SELECT, INSERT, UPDATE ON study_onboarding TO crianzapp_app;
            GRANT INSERT ON audit_event TO crianzapp_app;
            GRANT EXECUTE ON FUNCTION study_own_participant(uuid) TO crianzapp_app;
            GRANT EXECUTE ON FUNCTION study_facilitator_consent(uuid, uuid, boolean) TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("DROP FUNCTION study_facilitator_consent(uuid, uuid, boolean), study_own_participant(uuid)")
    op.execute("DROP TABLE audit_event, study_onboarding, role_grant, identity_study_link, study_participant")
