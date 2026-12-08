"""Persist tenant and channel scoped connector jobs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0066_connector_jobs"
down_revision = "0065_shop_sale_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connector_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel", sa.String(48), nullable=False),
        sa.Column("request_key", sa.String(128), nullable=False),
        sa.Column("job_type", sa.String(20), nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("attempt", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("clock_timestamp()")),
        sa.Column("not_before", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("clock_timestamp()")),
        sa.Column("claim_id", sa.Uuid()),
        sa.Column("lease_end", sa.DateTime(timezone=True)),
        sa.Column("outcome", JSONB),
        sa.UniqueConstraint("tenant_id", "channel", "request_key", name="uq_connector_jobs_request"),
        sa.CheckConstraint("channel ~ '^[a-z0-9][a-z0-9_-]{0,47}$'", name="ck_connector_jobs_channel"),
        sa.CheckConstraint("job_type IN ('pull_orders', 'push_statuses', 'publish_catalog')", name="ck_connector_jobs_type"),
        sa.CheckConstraint("status IN ('pending', 'running', 'succeeded', 'failed')", name="ck_connector_jobs_state"),
        sa.CheckConstraint("max_attempts BETWEEN 1 AND 10 AND attempt BETWEEN 0 AND max_attempts",
                           name="ck_connector_jobs_attempt"),
        sa.CheckConstraint("status <> 'running' OR (claim_id IS NOT NULL AND lease_end IS NOT NULL)",
                           name="ck_connector_jobs_lease"),
    )
    op.create_index("ix_connector_jobs_scope_due", "connector_jobs", ["tenant_id", "channel", "status", "not_before"])
    op.execute("ALTER TABLE connector_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE connector_jobs FORCE ROW LEVEL SECURITY")
    scope = "tenant_id = current_setting('app.tenant_id', true)"
    op.execute(f"CREATE POLICY connector_jobs_tenant ON connector_jobs USING ({scope}) WITH CHECK ({scope})")


def downgrade() -> None:
    op.drop_table("connector_jobs")
