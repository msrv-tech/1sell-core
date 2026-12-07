"""Record the payment secret reference on the agent checkout reservation."""

from alembic import op
import sqlalchemy as sa


revision = "0055_tenant_payment_config"
down_revision = "0054_exports_tenant"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_checkout_quotes", sa.Column("payment_secret_ref", sa.Text()))


def downgrade() -> None:
    op.drop_column("agent_checkout_quotes", "payment_secret_ref")
