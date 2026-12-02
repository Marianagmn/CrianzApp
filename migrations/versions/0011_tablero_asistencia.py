"""Permisos acotados, asistencia y cortes de publicación de agregados (S8)."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE dashboard_admin_scope (
            account_id uuid NOT NULL REFERENCES identity_account (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            PRIMARY KEY (account_id, cohort_id),
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id)
        )
        """)
    op.execute("""
        CREATE TABLE study_attendance (
            session_id uuid NOT NULL REFERENCES program_session (id),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            marked_by uuid NOT NULL REFERENCES identity_account (id),
            attended boolean NOT NULL,
            marked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (session_id, participant_id)
        )
        """)
    op.execute("""
        CREATE TABLE dashboard_release (
            cohort_id uuid PRIMARY KEY REFERENCES program_cohort (id),
            cutoff date NOT NULL,
            membership_fingerprint bytea NOT NULL CHECK (octet_length(membership_fingerprint) = 32),
            report jsonb NOT NULL CHECK (jsonb_typeof(report) = 'object'),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
        """)
    op.execute("""
        CREATE FUNCTION dashboard_aggregate_role(actor uuid, cohort uuid) RETURNS text
        LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog AS $$
            SELECT g.role FROM public.role_grant g
            JOIN public.identity_account a ON a.id = g.account_id AND a.active AND a.verified_at IS NOT NULL
            JOIN public.program_cohort c ON c.id = cohort
            WHERE g.account_id = actor AND g.revoked_at IS NULL AND g.participant_id IS NULL
              AND g.starts_at <= statement_timestamp()
              AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
              AND (
                  (g.role = 'facilitator' AND g.study_id = c.study_id AND g.cohort_id = c.id)
                  OR (g.role = 'researcher' AND g.study_id = c.study_id AND g.cohort_id IS NULL)
                  OR (g.role = 'technical_admin' AND EXISTS (
                      SELECT 1 FROM public.dashboard_admin_scope s WHERE s.account_id = actor AND s.cohort_id = c.id
                  ))
              )
            ORDER BY CASE g.role WHEN 'facilitator' THEN 1 WHEN 'researcher' THEN 2 ELSE 3 END
            LIMIT 1
        $$
        """)
    op.execute("""
        CREATE FUNCTION dashboard_members(actor uuid, cohort uuid, synthetic boolean)
        RETURNS TABLE (participant_id uuid, started_at timestamptz, ended_at timestamptz, consent_stamp timestamptz)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
            SELECT m.participant_id, m.started_at, m.ended_at, cons.changed_at
            FROM public.study_membership m
            JOIN public.study_participant p ON p.id = m.participant_id AND p.active
            JOIN public.identity_study_link l ON l.participant_id = p.id
            JOIN public.identity_account a ON a.id = l.account_id AND a.active AND a.verified_at IS NOT NULL
            CROSS JOIN LATERAL (
                SELECT count(*) AS valid, max(r.occurred_at) AS changed_at
                FROM public.consent_version v
                CROSS JOIN LATERAL (
                    SELECT r.version, r.accepted, r.occurred_at
                    FROM public.consent_record r
                    WHERE r.account_id = a.id AND r.purpose = v.purpose
                    ORDER BY r.position DESC LIMIT 1
                ) r
                WHERE v.current_version AND v.purpose IN ('service', 'research')
                  AND (synthetic OR NOT v.draft) AND r.accepted AND r.version = v.version
            ) cons
            WHERE m.cohort_id = cohort AND cons.valid = 2 AND (
                public.dashboard_aggregate_role(actor, cohort) IS NOT NULL
                OR (p.cohort_id = cohort AND public.study_facilitator_consent(actor, p.id, synthetic))
            )
        $$
        """)
    op.execute("""
        CREATE FUNCTION dashboard_turns(actor uuid, cohort uuid, synthetic boolean)
        RETURNS TABLE (participant_id uuid, occurred_at timestamptz, mode text,
                       principle text, abstained boolean, escalated boolean)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
            SELECT m.participant_id, t.occurred_at, t.mode, t.principle, t.abstained, t.escalated
            FROM public.dashboard_members(actor, cohort, synthetic) m
            JOIN public.identity_study_link l ON l.participant_id = m.participant_id
            JOIN public.assistant_turn t ON t.account_id = l.account_id AND t.occurred_at >= m.started_at
                AND (m.ended_at IS NULL OR t.occurred_at < m.ended_at)
            WHERE public.dashboard_aggregate_role(actor, cohort) IS NOT NULL
        $$
        """)
    op.execute("""
        REVOKE ALL ON FUNCTION dashboard_aggregate_role(uuid, uuid),
            dashboard_members(uuid, uuid, boolean), dashboard_turns(uuid, uuid, boolean) FROM PUBLIC
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT ON dashboard_admin_scope TO crianzapp_app;
            GRANT SELECT, INSERT ON study_attendance, dashboard_release TO crianzapp_app;
            GRANT UPDATE (attended, marked_by, marked_at) ON study_attendance TO crianzapp_app;
            GRANT EXECUTE ON FUNCTION dashboard_aggregate_role(uuid, uuid),
                dashboard_members(uuid, uuid, boolean), dashboard_turns(uuid, uuid, boolean) TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP FUNCTION dashboard_turns(uuid, uuid, boolean), dashboard_members(uuid, uuid, boolean)")
    op.execute("DROP FUNCTION dashboard_aggregate_role(uuid, uuid)")
    op.execute("DROP TABLE dashboard_release, study_attendance, dashboard_admin_scope")
