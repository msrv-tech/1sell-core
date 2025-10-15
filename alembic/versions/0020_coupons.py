"""coupons table with RLS

Revision ID: 0020_coupons
Revises: 0019_carts_cart_items
Create Date: 2025-10-15
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0020_coupons"
down_revision = "0019_carts_cart_items"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # coupons table
    op.create_table(
        "coupons",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("discount_type", sa.String(length=20), nullable=False),  # 'percent' or 'fixed'
        sa.Column("discount_value", sa.Numeric(12, 2), nullable=False),
        sa.Column("valid_from", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("valid_until", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("max_uses", sa.Integer(), nullable=True),  # NULL = unlimited
        sa.Column("current_uses", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("min_order_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    # Unique constraint: code must be unique per tenant
    op.create_unique_constraint("uq_coupons_tenant_code", "coupons", ["tenant_id", "code"])

    # Index for lookup by tenant and code (for apply-coupon endpoint)
    op.create_index("ix_coupons_tenant_code", "coupons", ["tenant_id", "code"])
    
    # Index for TTL cleanup queries (find expired coupons)
    op.create_index("ix_coupons_valid_until", "coupons", ["valid_until"])
    
    # Index for filtering active coupons
    op.create_index("ix_coupons_active", "coupons", ["active"])

    # RLS enable + policies
    op.execute("ALTER TABLE coupons ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE coupons FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY coupons_tenant_isolation ON coupons
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS coupons_tenant_isolation ON coupons")
    op.execute("ALTER TABLE coupons DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_coupons_active", table_name="coupons")
    op.drop_index("ix_coupons_valid_until", table_name="coupons")
    op.drop_index("ix_coupons_tenant_code", table_name="coupons")
    op.drop_constraint("uq_coupons_tenant_code", "coupons", type_="unique")
    op.drop_table("coupons")


