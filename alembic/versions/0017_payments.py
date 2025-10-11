"""payments table for emulator

Revision ID: 0017_payments
Revises: 0016_password_resets
Create Date: 2025-10-11
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0017_payments"
down_revision = "0016_password_resets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("order_id", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_payments_order", "payments", ["order_id"]) 


def downgrade() -> None:
    op.drop_index("ix_payments_order", table_name="payments")
    op.drop_table("payments")



