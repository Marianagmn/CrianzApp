"""Conservar el instante programado de los recordatorios sintéticos."""

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE booster_delivery ADD COLUMN scheduled_at timestamptz;
        UPDATE booster_delivery SET scheduled_at = created_at;
        ALTER TABLE booster_delivery ALTER COLUMN scheduled_at SET DEFAULT statement_timestamp(),
          ALTER COLUMN scheduled_at SET NOT NULL,
          ADD CONSTRAINT booster_schedule_window CHECK (scheduled_at < expires_at);
        """)


def downgrade() -> None:
    op.execute("ALTER TABLE booster_delivery DROP COLUMN scheduled_at")
