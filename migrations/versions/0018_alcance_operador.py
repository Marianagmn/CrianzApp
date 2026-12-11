"""Acotar y auditar resolución de cuentas y verificar cambios de alcance."""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def _trigger(evento: str) -> None:
    op.execute("DROP TRIGGER role_grant_alcance ON public.role_grant")
    op.execute(f"""
        CREATE TRIGGER role_grant_alcance BEFORE {evento} ON public.role_grant
        FOR EACH ROW EXECUTE FUNCTION public.role_grant_alcance_vigente()
        """)


def upgrade() -> None:
    _trigger("INSERT OR UPDATE OF study_id, cohort_id, participant_id")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            REVOKE EXECUTE ON FUNCTION public.study_account_id(text) FROM crianzapp_operador;
          END IF;
        END $$;
        CREATE FUNCTION public.study_account_id(p_actor uuid, p_study uuid, p_email text, p_request uuid)
        RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
          v_account uuid;
          v_allowed boolean;
        BEGIN
          BEGIN
            PERFORM public.study_require_operator(p_actor, p_study);
            v_allowed := true;
          EXCEPTION WHEN raise_exception THEN
            v_allowed := false;
          END;
          IF v_allowed THEN
            SELECT a.id INTO v_account
            FROM public.identity_account a
            WHERE a.email = lower(btrim(p_email)) AND a.active AND a.verified_at IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM public.identity_study_link l JOIN public.study_participant p ON p.id = l.participant_id
                WHERE l.account_id = a.id AND p.study_id <> p_study
              )
              AND NOT EXISTS (
                SELECT 1 FROM public.role_grant g WHERE g.account_id = a.id AND g.revoked_at IS NULL
                AND g.study_id IS NOT NULL AND g.study_id <> p_study
              );
          END IF;
          INSERT INTO public.audit_event (id, actor_id, effective_role, action, object_kind, outcome, request_id)
          VALUES (gen_random_uuid(), CASE WHEN v_allowed THEN p_actor END,
            CASE WHEN v_allowed THEN 'study_operator' END, 'account_lookup', 'account',
            CASE WHEN v_account IS NULL THEN 'denied' ELSE 'success' END, p_request);
          RETURN v_account;
        END $$;
        REVOKE ALL ON FUNCTION public.study_account_id(uuid, uuid, text, uuid) FROM PUBLIC;
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            GRANT EXECUTE ON FUNCTION public.study_account_id(uuid, uuid, text, uuid) TO crianzapp_operador;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("""
        DROP FUNCTION public.study_account_id(uuid, uuid, text, uuid);
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_operador') THEN
            GRANT EXECUTE ON FUNCTION public.study_account_id(text) TO crianzapp_operador;
          END IF;
        END $$;
        """)
    _trigger("INSERT")
