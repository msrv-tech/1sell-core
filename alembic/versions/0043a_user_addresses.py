"""create user_addresses table

Revision ID: 0043a
Revises: 0042a
Create Date: 2025-11-07 01:48:00

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa  # type: ignore[import]
from sqlalchemy.dialects import postgresql as pg  # type: ignore[import]


revision = "0043a"
down_revision = "0042a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_addresses",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")),
        sa.Column("display", sa.Text(), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("postal_code", sa.String(length=32), nullable=True),
        sa.Column("region", sa.Text(), nullable=True),
        sa.Column("city", sa.Text(), nullable=True),
        sa.Column("street", sa.Text(), nullable=True),
        sa.Column("house", sa.Text(), nullable=True),
        sa.Column("block", sa.Text(), nullable=True),
        sa.Column("apartment", sa.Text(), nullable=True),
        sa.Column("meta", pg.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("last_used_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )

    op.create_index("ix_user_addresses_user", "user_addresses", ["tenant_id", "user_id"])
    op.create_index("ix_user_addresses_last_used", "user_addresses", ["tenant_id", "last_used_at"])
    op.create_index(
        "uq_user_addresses_default",
        "user_addresses",
        ["tenant_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    # Включаем RLS и политику по tenant
    op.execute("ALTER TABLE user_addresses ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_addresses FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY user_addresses_tenant_isolation ON user_addresses
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS user_addresses_tenant_isolation ON user_addresses")
    op.execute("ALTER TABLE user_addresses DISABLE ROW LEVEL SECURITY")
    op.drop_index("uq_user_addresses_default", table_name="user_addresses")
    op.drop_index("ix_user_addresses_last_used", table_name="user_addresses")
    op.drop_index("ix_user_addresses_user", table_name="user_addresses")
    op.drop_table("user_addresses")


