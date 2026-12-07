"""Keep YooKassa receipt dispatch data separate from shared payment records."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0064_yookassa_receipts"
down_revision = "0063_storefront_order_payment"
branch_labels = None
depends_on = None

TABLE = "yookassa_payment_receipts"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("payment_id", sa.String(64), primary_key=True),
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False),
        sa.Column("receipt", JSONB()),
        sa.Column("registration_status", sa.String(16)),
    )
    op.create_index("ix_yookassa_receipts_order_id", TABLE, ["order_id"])
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY store_isolation ON {TABLE}
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true))
    """)


def downgrade() -> None:
    op.drop_table(TABLE)
