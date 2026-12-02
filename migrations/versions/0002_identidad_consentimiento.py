"""Cuentas, tokens, sesiones y evidencia de consentimiento (S3)."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE identity_account (
            id uuid PRIMARY KEY,
            email varchar(254) NOT NULL UNIQUE CHECK (email = lower(email)),
            password_hash text NOT NULL,
            active boolean NOT NULL DEFAULT true,
            verified_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            password_changed_at timestamptz NOT NULL DEFAULT now()
        )
        """)
    op.execute("""
        CREATE TABLE identity_invitation (
            digest char(64) PRIMARY KEY,
            email varchar(254) NOT NULL,
            expires_at timestamptz NOT NULL
        )
        """)
    op.execute("""
        CREATE TABLE identity_token (
            digest char(64) PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES identity_account(id),
            purpose text NOT NULL CHECK (purpose IN ('verify', 'recovery')),
            expires_at timestamptz NOT NULL,
            UNIQUE (account_id, purpose)
        )
        """)
    op.execute("""
        CREATE TABLE identity_session (
            digest char(64) PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES identity_account(id),
            csrf_secret text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_used timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL
        )
        """)
    op.execute("CREATE INDEX ix_identity_session_account ON identity_session (account_id)")
    op.execute("CREATE INDEX ix_identity_session_expiry ON identity_session (expires_at)")
    op.execute("CREATE INDEX ix_identity_session_idle ON identity_session (last_used)")
    op.execute("""
        CREATE TABLE identity_throttle (
            scope char(64) PRIMARY KEY,
            attempts integer NOT NULL CHECK (attempts > 0),
            blocked_until timestamptz,
            expires_at timestamptz NOT NULL
        )
        """)
    op.execute("CREATE INDEX ix_identity_throttle_expiry ON identity_throttle (expires_at)")
    op.execute("""
        CREATE TABLE consent_version (
            purpose text NOT NULL CHECK (purpose IN ('service', 'research', 'contact', 'whatsapp')),
            version text NOT NULL,
            text_ref text NOT NULL,
            draft boolean NOT NULL,
            current_version boolean NOT NULL,
            PRIMARY KEY (purpose, version)
        )
        """)
    op.execute("CREATE UNIQUE INDEX uq_consent_current ON consent_version (purpose) WHERE current_version")
    op.execute("""
        INSERT INTO consent_version VALUES
        ('service', 'draft-1', 'BORRADOR: prestación del servicio sintético', true, true),
        ('research', 'draft-1', 'BORRADOR: investigación con datos sintéticos', true, true),
        ('contact', 'draft-1', 'BORRADOR: preferencia de contacto simulado', true, true),
        ('whatsapp', 'draft-1', 'BORRADOR: preferencia simulada de WhatsApp', true, true)
        """)
    op.execute("""
        CREATE TABLE consent_record (
            id uuid PRIMARY KEY,
            position bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
            account_id uuid NOT NULL REFERENCES identity_account(id),
            actor_id uuid NOT NULL REFERENCES identity_account(id),
            purpose text NOT NULL,
            version text NOT NULL,
            accepted boolean NOT NULL,
            channel text NOT NULL CHECK (channel IN ('web', 'api')),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (actor_id = account_id),
            FOREIGN KEY (purpose, version) REFERENCES consent_version (purpose, version)
        )
        """)
    op.execute("CREATE INDEX ix_consent_account_latest ON consent_record (account_id, purpose, position DESC)")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE ALL ON identity_account, identity_invitation, identity_token,
              identity_session, identity_throttle, consent_version, consent_record FROM crianzapp_app;
            GRANT SELECT, INSERT ON identity_account TO crianzapp_app;
            GRANT UPDATE (password_hash, verified_at, password_changed_at) ON identity_account TO crianzapp_app;
            GRANT SELECT, DELETE ON identity_invitation TO crianzapp_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON identity_token, identity_throttle TO crianzapp_app;
            GRANT SELECT, INSERT, DELETE ON identity_session TO crianzapp_app;
            GRANT UPDATE (last_used) ON identity_session TO crianzapp_app;
            GRANT SELECT ON consent_version TO crianzapp_app;
            GRANT SELECT, INSERT ON consent_record TO crianzapp_app;
            GRANT USAGE ON SEQUENCE consent_record_position_seq TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute(
        "DROP TABLE consent_record, consent_version, identity_throttle, identity_session, "
        "identity_token, identity_invitation, identity_account"
    )
