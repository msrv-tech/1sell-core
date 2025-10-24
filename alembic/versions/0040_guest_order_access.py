"""guest order access tokens

Revision ID: 0039_guest_order_access
Revises: 0038_payments_additional_fields
Create Date: 2025-01-27
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0040_guest_order_access"
down_revision = '0039_payments_additional_fields'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаём таблицу для токенов доступа к гостевым заказам
    op.create_table(
        "guest_order_access",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("access_token", sa.String(length=64), nullable=False, unique=True),
        sa.Column("order_id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    
    # Создаём индексы
    op.create_index("ix_guest_order_access_token", "guest_order_access", ["access_token"])
    op.create_index("ix_guest_order_access_order", "guest_order_access", ["order_id"])
    op.create_index("ix_guest_order_access_email", "guest_order_access", ["email"])
    op.create_index("ix_guest_order_access_expires", "guest_order_access", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_guest_order_access_expires", table_name="guest_order_access")
    op.drop_index("ix_guest_order_access_email", table_name="guest_order_access")
    op.drop_index("ix_guest_order_access_order", table_name="guest_order_access")
    op.drop_index("ix_guest_order_access_token", table_name="guest_order_access")
    op.drop_table("guest_order_access")
