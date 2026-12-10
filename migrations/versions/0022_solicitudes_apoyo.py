"""Solicitudes voluntarias de apoyo sintético, separadas de las señales RF-10."""

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE support_request (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            request_key uuid NOT NULL,
            category text NOT NULL CHECK (category IN ('programa', 'practica', 'otro')),
            time_preference text NOT NULL CHECK (time_preference IN ('manana', 'tarde', 'sin_preferencia')),
            channel text NOT NULL CHECK (channel IN ('plataforma', 'llamada')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            assigned_to uuid REFERENCES identity_account (id),
            assigned_at timestamptz,
            closed_at timestamptz,
            cancelled_at timestamptz,
            UNIQUE (participant_id, request_key),
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            CHECK ((assigned_to IS NULL) = (assigned_at IS NULL)),
            CHECK (assigned_at IS NULL OR assigned_at >= created_at),
            CHECK (closed_at IS NULL OR (assigned_at IS NOT NULL AND closed_at >= assigned_at)),
            CHECK (cancelled_at IS NULL OR (closed_at IS NULL AND cancelled_at >= created_at))
        );
        CREATE UNIQUE INDEX ix_support_one_open ON support_request (participant_id)
          WHERE closed_at IS NULL AND cancelled_at IS NULL;
        CREATE INDEX ix_support_participant_created ON support_request (participant_id, created_at);
        """)
    op.execute("""
        CREATE FUNCTION support_facilitator_permitted(actor uuid, subject uuid, cohort uuid)
        RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE owner_id uuid;
        BEGIN
          SELECT a.id INTO owner_id
          FROM public.study_participant p
          JOIN public.identity_study_link l ON l.participant_id = p.id
          JOIN public.identity_account a ON a.id = l.account_id AND a.active AND a.verified_at IS NOT NULL
          WHERE p.id = subject AND p.active AND p.cohort_id = cohort AND EXISTS (
            SELECT 1 FROM public.role_grant g JOIN public.identity_account f ON f.id = g.account_id
            WHERE g.account_id = actor AND f.active AND f.verified_at IS NOT NULL AND g.role = 'facilitator'
              AND g.participant_id = p.id AND g.study_id = p.study_id AND g.cohort_id = cohort
              AND g.revoked_at IS NULL AND g.starts_at <= statement_timestamp()
              AND (g.ends_at IS NULL OR g.ends_at > statement_timestamp())
          )
          FOR SHARE OF a;
          IF owner_id IS NULL THEN RETURN false; END IF;
          RETURN (
            SELECT count(*) FROM public.consent_version v
            CROSS JOIN LATERAL (
                SELECT r.accepted, r.version FROM public.consent_record r
                WHERE r.account_id = owner_id AND r.purpose = v.purpose ORDER BY r.position DESC LIMIT 1
            ) r
            WHERE v.current_version AND v.purpose IN ('service', 'contact') AND r.accepted AND r.version = v.version
          ) = 2;
        END $$;
        """)
    op.execute("""
        CREATE FUNCTION support_cancel_open(subject uuid, actor uuid) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
          WITH canceladas AS (
            UPDATE public.support_request SET cancelled_at = clock_timestamp()
            WHERE participant_id = subject AND closed_at IS NULL AND cancelled_at IS NULL RETURNING id
          )
          INSERT INTO public.audit_event (id, actor_id, action, object_kind, object_id, outcome, request_id)
          SELECT gen_random_uuid(), actor, 'support_cancel', 'support_request', id, 'success', gen_random_uuid()
          FROM canceladas
        $$;
        CREATE FUNCTION support_cancel_on_consent() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
          PERFORM public.support_cancel_open(
              (SELECT participant_id FROM public.identity_study_link WHERE account_id = NEW.account_id),
              NEW.account_id
          );
          RETURN NEW;
        END $$;
        CREATE TRIGGER support_cancel_on_consent AFTER INSERT ON consent_record
          FOR EACH ROW WHEN (NOT NEW.accepted AND NEW.purpose IN ('service', 'contact'))
          EXECUTE FUNCTION support_cancel_on_consent();
        CREATE FUNCTION support_cancel_on_membership() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
          PERFORM public.support_cancel_open(OLD.id, NULL);
          RETURN NEW;
        END $$;
        CREATE TRIGGER support_cancel_on_membership AFTER UPDATE OF active, cohort_id ON study_participant
          FOR EACH ROW WHEN ((OLD.active AND NOT NEW.active) OR OLD.cohort_id IS DISTINCT FROM NEW.cohort_id)
          EXECUTE FUNCTION support_cancel_on_membership();
        REVOKE ALL ON FUNCTION support_facilitator_permitted(uuid, uuid, uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION support_cancel_open(uuid, uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION support_cancel_on_consent() FROM PUBLIC;
        REVOKE ALL ON FUNCTION support_cancel_on_membership() FROM PUBLIC;
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT, INSERT ON support_request TO crianzapp_app;
            GRANT UPDATE (assigned_to, assigned_at, closed_at) ON support_request TO crianzapp_app;
            GRANT EXECUTE ON FUNCTION support_facilitator_permitted(uuid, uuid, uuid) TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER support_cancel_on_membership ON study_participant;
        DROP TRIGGER support_cancel_on_consent ON consent_record;
        DROP FUNCTION support_cancel_on_membership();
        DROP FUNCTION support_cancel_on_consent();
        DROP FUNCTION support_cancel_open(uuid, uuid);
        DROP FUNCTION support_facilitator_permitted(uuid, uuid, uuid);
        DROP TABLE support_request;
        """)
