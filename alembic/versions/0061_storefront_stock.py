"""Store the currency and request fingerprint of storefront reservations."""

import sqlalchemy as sa
from alembic import op

revision = "0061_storefront_stock"
down_revision = "0060_seller_memberships"
branch_labels = None
depends_on = None

TABLE = "agent_stock_reservations"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("currency", sa.String(3)))
    op.add_column(TABLE, sa.Column("request_hash", sa.String(64)))
    op.add_column(TABLE, sa.Column("checkout_key", sa.String(64)))
    op.create_unique_constraint("uq_storefront_checkout_key", TABLE, ["tenant_id", "checkout_key"])


def downgrade() -> None:
    op.drop_constraint("uq_storefront_checkout_key", TABLE, type_="unique")
    op.drop_column(TABLE, "checkout_key")
    op.drop_column(TABLE, "request_hash")
    op.drop_column(TABLE, "currency")
