"""Ofertas, respuestas y actividad seudonimizada generadas en el servidor (S7)."""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE checkin_offer (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            item_id uuid REFERENCES content_item (id),
            kind text NOT NULL CHECK (kind IN ('estres', 'modulo', 'practica')),
            period date,
            offered_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL,
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            UNIQUE NULLS NOT DISTINCT (participant_id, kind, item_id, period),
            UNIQUE (id, participant_id, kind),
            CHECK ((kind = 'estres') = (item_id IS NULL)),
            CHECK ((kind = 'modulo') = (period IS NULL)),
            CHECK (expires_at > offered_at)
        )
        """)
    op.execute("CREATE INDEX ix_checkin_offer_cohort ON checkin_offer (study_id, cohort_id, offered_at)")
    op.execute("""
        CREATE TABLE checkin_response (
            offer_id uuid PRIMARY KEY,
            participant_id uuid NOT NULL,
            kind text NOT NULL,
            request_key uuid NOT NULL,
            request_fingerprint bytea NOT NULL CHECK (octet_length(request_fingerprint) = 32),
            value smallint,
            sentiment text CHECK (sentiment IN ('positivo', 'neutral', 'negativo')),
            responded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE (participant_id, request_key),
            FOREIGN KEY (offer_id, participant_id, kind) REFERENCES checkin_offer (id, participant_id, kind),
            CHECK (
                value IS NULL OR (kind = 'estres' AND value BETWEEN 1 AND 5)
                OR (kind = 'modulo' AND value BETWEEN 1 AND 3)
                OR (kind = 'practica' AND value BETWEEN 0 AND 4)
            ),
            CHECK (sentiment IS NULL OR (kind = 'modulo' AND value IS NOT NULL))
        )
        """)
    op.execute("""
        CREATE TABLE study_activity (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            participant_id uuid NOT NULL REFERENCES study_participant (id),
            study_id uuid NOT NULL,
            cohort_id uuid NOT NULL,
            kind text NOT NULL CHECK (kind IN ('inicio_sesion', 'modulo_abierto', 'modulo_completado')),
            item_id uuid REFERENCES content_item (id),
            version_id uuid REFERENCES content_version (id),
            local_day date NOT NULL,
            occurred_at timestamptz NOT NULL,
            estimated_seconds integer CHECK (estimated_seconds BETWEEN 0 AND 1200),
            FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id),
            CHECK ((kind = 'inicio_sesion') = (item_id IS NULL AND version_id IS NULL)),
            CHECK ((item_id IS NULL) = (version_id IS NULL)),
            CHECK (estimated_seconds IS NULL OR kind = 'modulo_completado')
        )
        """)
    op.execute("""
        CREATE UNIQUE INDEX ux_activity_open
        ON study_activity (participant_id, cohort_id, item_id, version_id, local_day) WHERE kind = 'modulo_abierto'
        """)
    op.execute("CREATE INDEX ix_activity_cohort ON study_activity (study_id, cohort_id, occurred_at)")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON checkin_offer, checkin_response, study_activity FROM crianzapp_app;
            GRANT SELECT, INSERT ON checkin_offer, checkin_response, study_activity TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TABLE checkin_response, checkin_offer, study_activity")
