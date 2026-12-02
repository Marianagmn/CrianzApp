"""Señales seudonimizadas de protección y seguimiento (S9, SUP-18 borrador)."""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE safety_signal (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            category text NOT NULL,
            source text NOT NULL,
            episode_start timestamptz,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            assigned_to uuid REFERENCES identity_account (id),
            assigned_at timestamptz,
            acknowledged_at timestamptz,
            closed_at timestamptz,
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            CHECK (
                (source IN ('chat', 'simulador') AND category IN ('autolesion', 'abuso', 'riesgo_adulto'))
                OR (source = 'checkin' AND category = 'estres')
                OR (source = 'actividad' AND category = 'inactividad')
            ),
            CHECK ((source = 'actividad') = (episode_start IS NOT NULL)),
            CHECK ((assigned_to IS NULL) = (assigned_at IS NULL)),
            CHECK (assigned_at IS NULL OR assigned_at >= created_at),
            CHECK (acknowledged_at IS NULL OR (assigned_at IS NOT NULL AND acknowledged_at >= assigned_at)),
            CHECK (closed_at IS NULL OR (acknowledged_at IS NOT NULL AND closed_at >= acknowledged_at)),
            UNIQUE (participant_id, cohort_id, source, episode_start)
        )
        """)
    op.execute("""
        CREATE UNIQUE INDEX ux_safety_signal_pending ON safety_signal (participant_id, cohort_id, source, category)
        WHERE closed_at IS NULL
        """)
    op.execute("CREATE INDEX ix_safety_queue ON safety_signal (cohort_id, created_at) WHERE closed_at IS NULL")
    op.execute("""
        CREATE FUNCTION study_signal_inactivity(p_operator uuid, p_study uuid, p_request uuid) RETURNS integer
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE insertadas integer;
        BEGIN
          PERFORM public.study_require_operator(p_operator, p_study);
          WITH sujetos AS (
            SELECT m.participant_id, m.study_id, m.cohort_id, greatest(
                m.started_at,
                (SELECT max(e.occurred_at) FROM public.study_activity e
                    WHERE e.participant_id = m.participant_id AND e.cohort_id = m.cohort_id
                      AND e.occurred_at >= m.started_at),
                (SELECT max(r.responded_at) FROM public.checkin_offer o
                    JOIN public.checkin_response r ON r.offer_id = o.id
                    WHERE o.participant_id = m.participant_id AND o.cohort_id = m.cohort_id
                      AND r.responded_at >= m.started_at AND r.value IS NOT NULL),
                (SELECT max(t.occurred_at) FROM public.assistant_turn t
                    WHERE t.account_id = a.id AND t.occurred_at >= m.started_at)
            ) AS episodio
            FROM public.study_membership m
            JOIN public.study_participant p ON p.id = m.participant_id AND p.active AND p.cohort_id = m.cohort_id
            JOIN public.identity_study_link l ON l.participant_id = m.participant_id
            JOIN public.identity_account a ON a.id = l.account_id AND a.active AND a.verified_at IS NOT NULL
            JOIN public.program_cohort c ON c.id = m.cohort_id
            WHERE m.study_id = p_study AND m.ended_at IS NULL
              AND (statement_timestamp() AT TIME ZONE 'America/Bogota')::date
                    BETWEEN c.starts_on AND (c.starts_on + c.weeks * 7 - 1)
              AND 2 = (
                  SELECT count(*) FROM public.consent_version v
                  CROSS JOIN LATERAL (
                      SELECT r.version, r.accepted FROM public.consent_record r
                      WHERE r.account_id = a.id AND r.purpose = v.purpose ORDER BY r.position DESC LIMIT 1
                  ) r
                  WHERE v.current_version AND v.purpose IN ('service', 'research')
                    AND r.version = v.version AND r.accepted
              )
          ), senales AS (
            INSERT INTO public.safety_signal (participant_id, study_id, cohort_id, category, source, episode_start)
            SELECT participant_id, study_id, cohort_id, 'inactividad', 'actividad', episodio
            FROM sujetos WHERE episodio <= statement_timestamp() - interval '7 days'
            ON CONFLICT DO NOTHING RETURNING id
          )
          INSERT INTO public.audit_event (id, actor_id, effective_role, action, object_kind,
                                          object_id, outcome, request_id)
          SELECT gen_random_uuid(), p_operator, 'study_operator', 'safety_emit',
                 'safety_signal', id, 'success', p_request
          FROM senales;
          GET DIAGNOSTICS insertadas = ROW_COUNT;
          RETURN insertadas;
        END $$;
        """)
    op.execute("REVOKE ALL ON FUNCTION study_signal_inactivity(uuid, uuid, uuid) FROM PUBLIC")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT, INSERT ON safety_signal TO crianzapp_app;
            GRANT UPDATE (assigned_to, assigned_at, acknowledged_at, closed_at) ON safety_signal TO crianzapp_app;
          END IF;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            GRANT EXECUTE ON FUNCTION study_signal_inactivity(uuid, uuid, uuid) TO crianzapp_operador;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP FUNCTION study_signal_inactivity(uuid, uuid, uuid)")
    op.execute("DROP TABLE safety_signal")
