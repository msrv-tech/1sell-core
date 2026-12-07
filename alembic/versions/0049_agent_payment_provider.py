"""Pin provider configuration and retry horizon for agent payments."""

from alembic import op
import sqlalchemy as sa


revision = "0049_agent_payment_provider"
down_revision = "0048_agent_purchase"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_checkout_quotes", sa.Column("payment_provider", sa.Text()))
    op.add_column("agent_checkout_quotes", sa.Column("payment_shop_id", sa.Text()))
    op.add_column("agent_checkout_quotes", sa.Column("payment_return_url", sa.Text()))
    op.add_column("agent_checkout_quotes", sa.Column("payment_reserved_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    for column in ("payment_reserved_at", "payment_return_url", "payment_shop_id", "payment_provider"):
        op.drop_column("agent_checkout_quotes", column)
