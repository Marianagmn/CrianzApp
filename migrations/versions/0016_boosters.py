"""Booster opt-in y medición idempotente sin acceso web al envío (S13)."""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE booster_delivery (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            account_id uuid NOT NULL REFERENCES identity_account (id),
            item_id uuid NOT NULL REFERENCES content_item (id),
            channel text NOT NULL DEFAULT 'whatsapp' CHECK (channel = 'whatsapp'),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            expires_at timestamptz NOT NULL,
            simulated_at timestamptz,
            cancelled_at timestamptz,
            CHECK (expires_at > created_at)
        )
        """)
    op.execute("CREATE INDEX ix_booster_recipient ON booster_delivery (account_id)")
    op.execute("""
        CREATE TABLE booster_click (
            delivery_id uuid PRIMARY KEY REFERENCES booster_delivery (id),
            clicked_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
        """)
    op.execute("""
        CREATE FUNCTION booster_allowed(recipient uuid, synthetic boolean) RETURNS boolean
        LANGUAGE sql STABLE SET search_path = pg_catalog AS $$
            SELECT (
                SELECT count(*) FROM public.consent_version v
                CROSS JOIN LATERAL (
                    SELECT r.accepted, r.version FROM public.consent_record r
                    WHERE r.account_id = recipient AND r.purpose = v.purpose ORDER BY r.position DESC LIMIT 1
                ) r
                WHERE v.current_version AND v.purpose IN ('service','whatsapp')
                  AND (synthetic OR NOT v.draft) AND r.accepted AND r.version = v.version
            ) = 2 AND EXISTS (
                SELECT 1 FROM public.identity_account a
                JOIN public.identity_study_link l ON l.account_id = a.id
                JOIN public.study_participant p ON p.id = l.participant_id AND p.active
                WHERE a.id = recipient AND a.active AND a.verified_at IS NOT NULL
            )
        $$
        """)
    op.execute("""
        CREATE FUNCTION booster_record_click(envio uuid, synthetic boolean) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE creado uuid;
        BEGIN
          INSERT INTO public.booster_click (delivery_id)
          SELECT d.id FROM public.booster_delivery d
          WHERE d.id = envio AND d.simulated_at IS NOT NULL AND d.cancelled_at IS NULL
              AND d.expires_at > clock_timestamp() AND public.booster_allowed(d.account_id, synthetic)
          ON CONFLICT DO NOTHING RETURNING delivery_id INTO creado;
          RETURN creado IS NOT NULL;
        END $$;
        """)
    op.execute("""
        CREATE FUNCTION booster_cancel_on_withdrawal() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
          IF NOT NEW.accepted AND NEW.purpose IN ('service', 'whatsapp') THEN
            UPDATE public.booster_delivery SET cancelled_at = clock_timestamp()
            WHERE account_id = NEW.account_id AND simulated_at IS NULL AND cancelled_at IS NULL;
          END IF;
          RETURN NEW;
        END $$;
        """)
    op.execute("""
        CREATE TRIGGER booster_consent_withdraw AFTER INSERT ON consent_record
        FOR EACH ROW EXECUTE FUNCTION booster_cancel_on_withdrawal()
        """)
    op.execute("""
        REVOKE ALL ON FUNCTION booster_allowed(uuid, boolean), booster_record_click(uuid, boolean),
            booster_cancel_on_withdrawal() FROM PUBLIC
        """)
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT EXECUTE ON FUNCTION booster_record_click(uuid, boolean) TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TRIGGER booster_consent_withdraw ON consent_record")
    op.execute("DROP FUNCTION booster_record_click(uuid, boolean), booster_cancel_on_withdrawal()")
    op.execute("DROP FUNCTION booster_allowed(uuid, boolean)")
    op.execute("DROP TABLE booster_click, booster_delivery")
