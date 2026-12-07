"""Persist server-side YooKassa refund dispatch reservations."""

import sqlalchemy as sa
from alembic import op

revision = "0062_yookassa_refund_intents"
down_revision = "0061_storefront_stock"
branch_labels = None
depends_on = None

TABLE = "payment_refunds"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("request_key_hash", sa.String(64)))
    op.add_column(TABLE, sa.Column("retry_deadline", sa.DateTime(timezone=True)))
    op.create_unique_constraint(
        "uq_payment_refund_request", TABLE, ["payment_id", "request_key_hash"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_payment_refund_request", TABLE, type_="unique")
    op.drop_column(TABLE, "retry_deadline")
    op.drop_column(TABLE, "request_key_hash")
