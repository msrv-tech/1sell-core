"""payments additional fields

Revision ID: 0038_payments_additional_fields
Revises: 0037_orders_guest_fields
Create Date: 2025-01-27
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0038_payments_additional_fields"
down_revision = "0037_orders_guest_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем дополнительные поля для платежей
    op.add_column("payments", sa.Column("payment_method", sa.String(length=32), nullable=True))
    op.add_column("payments", sa.Column("description", sa.String(length=255), nullable=True))
    op.add_column("payments", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("payments", sa.Column("failure_reason", sa.String(length=255), nullable=True))
    op.add_column("payments", sa.Column("external_transaction_id", sa.String(length=128), nullable=True))
    
    # Создаём индексы
    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_updated_at", "payments", ["updated_at"])
    op.create_index("ix_payments_external_transaction", "payments", ["external_transaction_id"])


def downgrade() -> None:
    op.drop_index("ix_payments_external_transaction", table_name="payments")
    op.drop_index("ix_payments_updated_at", table_name="payments")
    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_column("payments", "external_transaction_id")
    op.drop_column("payments", "failure_reason")
    op.drop_column("payments", "updated_at")
    op.drop_column("payments", "description")
    op.drop_column("payments", "payment_method")
