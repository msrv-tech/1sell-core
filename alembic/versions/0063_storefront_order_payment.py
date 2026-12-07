"""Bind guest payment access and provider dispatch to storefront reservations."""

import sqlalchemy as sa
from alembic import op

revision = "0063_storefront_order_payment"
down_revision = "0062_yookassa_refund_intents"
branch_labels = None
depends_on = None

TABLE = "agent_stock_reservations"
COLUMNS = (
    sa.Column("guest_session_hash", sa.String(64)),
    sa.Column("guest_session_expires_at", sa.DateTime(timezone=True)),
    sa.Column("payment_id", sa.String(64)),
    sa.Column("payment_provider", sa.String(64)),
    sa.Column("payment_shop_id", sa.String(64)),
    sa.Column("payment_return_url", sa.Text()),
    sa.Column("payment_secret_ref", sa.Text()),
    sa.Column("payment_reserved_at", sa.DateTime(timezone=True)),
    sa.Column("payment_amount", sa.Numeric(12, 2)),
)


def upgrade() -> None:
    for column in COLUMNS:
        op.add_column(TABLE, column)


def downgrade() -> None:
    for column in reversed(COLUMNS):
        op.drop_column(TABLE, column.name)
