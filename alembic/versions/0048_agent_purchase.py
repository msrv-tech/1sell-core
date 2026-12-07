"""Persist the order and reserved payment identity for an agent quote."""

from alembic import op
import sqlalchemy as sa


revision = "0048_agent_purchase"
down_revision = "0047_agent_checkout"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_checkout_quotes", sa.Column("order_id", sa.Text()))
    op.add_column("agent_checkout_quotes", sa.Column("payment_id", sa.Text()))
    op.create_index("uq_agent_quote_order", "agent_checkout_quotes", ["order_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_agent_quote_order", table_name="agent_checkout_quotes")
    op.drop_column("agent_checkout_quotes", "payment_id")
    op.drop_column("agent_checkout_quotes", "order_id")
