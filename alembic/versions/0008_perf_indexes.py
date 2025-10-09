"""performance indexes

Revision ID: 0008_perf_indexes
Revises: 0007_audit_logs
Create Date: 2025-10-09
"""

from __future__ import annotations

from alembic import op


revision = "0008_perf_indexes"
down_revision = "0007_audit_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_products_updated_at ON products (updated_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_orders_updated_at ON orders (updated_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_orders_updated_at")
    op.execute("DROP INDEX IF EXISTS ix_products_updated_at")


