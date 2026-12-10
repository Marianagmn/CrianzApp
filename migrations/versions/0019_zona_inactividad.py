"""Usar la zona del estudio en la ventana local de inactividad."""

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION study_signal_inactivity(p_operator uuid, p_study uuid, p_request uuid, p_zone text)
        RETURNS integer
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
              AND (statement_timestamp() AT TIME ZONE p_zone)::date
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
    op.execute("""
        REVOKE ALL ON FUNCTION study_signal_inactivity(uuid, uuid, uuid, text) FROM PUBLIC;
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            REVOKE EXECUTE ON FUNCTION study_signal_inactivity(uuid, uuid, uuid) FROM crianzapp_operador;
            GRANT EXECUTE ON FUNCTION study_signal_inactivity(uuid, uuid, uuid, text) TO crianzapp_operador;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("""
        DROP FUNCTION study_signal_inactivity(uuid, uuid, uuid, text);
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            GRANT EXECUTE ON FUNCTION study_signal_inactivity(uuid, uuid, uuid) TO crianzapp_operador;
          END IF;
        END $$;
        """)
