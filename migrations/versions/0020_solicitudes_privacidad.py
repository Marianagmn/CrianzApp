"""Registro mínimo de solicitudes de derechos de la cuenta."""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE privacy_request (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            account_id uuid NOT NULL REFERENCES identity_account (id),
            kind text NOT NULL CHECK (kind IN ('consulta', 'correccion', 'retiro', 'supresion')),
            opened_at timestamptz NOT NULL DEFAULT statement_timestamp(),
            review_by timestamptz NOT NULL DEFAULT statement_timestamp() + interval '168 hours',
            referred_at timestamptz,
            assigned_to uuid REFERENCES identity_account (id),
            CHECK ((assigned_to IS NULL) = (referred_at IS NULL))
        );
        CREATE UNIQUE INDEX privacy_request_open ON privacy_request (account_id, kind)
          WHERE referred_at IS NULL;
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            GRANT SELECT ON privacy_request TO crianzapp_app;
            GRANT INSERT (account_id, kind) ON privacy_request TO crianzapp_app;
          END IF;
        END $$;
        """)


def downgrade() -> None:
    op.execute("DROP TABLE privacy_request")
