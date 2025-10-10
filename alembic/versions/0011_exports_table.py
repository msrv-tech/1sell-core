"""exports table for background order exports

Revision ID: 0011_exports_table
Revises: 0010_tenants_and_keys_tenant
Create Date: 2025-10-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0011_exports_table"
down_revision = "0011_idempotency_ttl"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("exports"):
        op.create_table(
            "exports",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("export_type", sa.Text(), nullable=False),  # e.g., orders
            sa.Column("result_format", sa.Text(), nullable=False),  # json|csv
            sa.Column("params", sa.JSON(), nullable=False),
            sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'pending'")),
            sa.Column("content", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.TIMESTAMP(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        )
    # idempotent index creation for CI/local flows
    op.execute("CREATE INDEX IF NOT EXISTS ix_exports_status_created ON exports (status, created_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_exports_status_created")
    op.execute("DROP TABLE IF EXISTS exports")



