"""tenants table and tenant_id in api_keys

Revision ID: 0010_tenants_and_keys_tenant
Revises: 0009_rls_tenant
Create Date: 2025-10-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0010_tenants_and_keys_tenant"
down_revision = "0009_rls_tenant"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.add_column("api_keys", sa.Column("tenant_id", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "tenant_id")
    op.drop_table("tenants")


