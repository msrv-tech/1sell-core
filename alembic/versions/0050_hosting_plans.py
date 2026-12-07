"""Persist hosting plan assignments for registered tenants."""

from alembic import op
import sqlalchemy as sa


revision = "0050_hosting_plans"
down_revision = "0049_agent_payment_provider"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_hosting_plans",
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("plan", sa.String(10), nullable=False),
        sa.CheckConstraint("plan IN ('free', 'pro', 'enterprise')", name="ck_tenant_hosting_plan"),
    )


def downgrade() -> None:
    op.drop_table("tenant_hosting_plans")
