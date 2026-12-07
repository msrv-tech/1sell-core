"""Store the tenant that owns each new order export."""

from alembic import op
import sqlalchemy as sa


revision = "0054_exports_tenant"
down_revision = "0053_agent_grant_controls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exports", sa.Column("tenant_id", sa.Text()))


def downgrade() -> None:
    op.drop_column("exports", "tenant_id")
