"""idempotency ttl_at index

Revision ID: 0011_idempotency_ttl
Revises: 0010_tenants_and_keys_tenant
Create Date: 2025-10-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0011_idempotency_ttl"
down_revision = "0010_tenants_and_keys_tenant"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # столбец уже есть с 0002, добавляем только индекс
    op.execute("CREATE INDEX IF NOT EXISTS ix_idempotency_expires_at ON idempotency (expires_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_idempotency_expires_at")


