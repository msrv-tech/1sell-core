"""orders guest fields

Revision ID: 0037_orders_guest_fields
Revises: 0036_add_idempotency_table
Create Date: 2025-01-27
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0038_orders_guest_fields"
down_revision = '0037_add_idempotency_table'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поля для гостевых заказов
    op.add_column("orders", sa.Column("guest_email", sa.String(length=255), nullable=True))
    op.add_column("orders", sa.Column("guest_phone", sa.String(length=20), nullable=True))
    op.add_column("orders", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    
    # Создаём индексы для поиска по гостевой информации
    op.create_index("ix_orders_guest_email", "orders", ["guest_email"])
    op.create_index("ix_orders_created_at", "orders", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_orders_created_at", table_name="orders")
    op.drop_index("ix_orders_guest_email", table_name="orders")
    op.drop_column("orders", "created_at")
    op.drop_column("orders", "guest_phone")
    op.drop_column("orders", "guest_email")
