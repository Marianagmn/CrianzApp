"""Reconcilia la evidencia de S3 y la revisión de estudio publicada."""

from alembic import op

revision = "0004"
down_revision = ("0003", "0002a")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE UPDATE ON identity_token, identity_throttle, study_onboarding FROM crianzapp_app;
            GRANT UPDATE (digest, expires_at) ON identity_token TO crianzapp_app;
            GRANT UPDATE (attempts, expires_at, blocked_until) ON identity_throttle TO crianzapp_app;
            GRANT UPDATE (schema_version, answers, updated_at) ON study_onboarding TO crianzapp_app;
          END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crianzapp_app') THEN
            REVOKE UPDATE (digest, expires_at) ON identity_token FROM crianzapp_app;
            REVOKE UPDATE (attempts, expires_at, blocked_until) ON identity_throttle FROM crianzapp_app;
            REVOKE UPDATE (schema_version, answers, updated_at) ON study_onboarding FROM crianzapp_app;
            GRANT UPDATE ON identity_token, identity_throttle, study_onboarding TO crianzapp_app;
          END IF;
        END $$
        """)
