"""carts and cart_items with RLS

Revision ID: 0019_carts_cart_items
Revises: 0018_orders_user_and_dates
Create Date: 2025-10-14
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0019_carts_cart_items"
down_revision = "0018_orders_user_and_dates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # carts
    op.create_table(
        "carts",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("guest_token", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_carts_user_id", "carts", ["user_id"]) 
    op.create_index("ix_carts_guest_token", "carts", ["guest_token"]) 

    # cart_items
    op.create_table(
        "cart_items",
        sa.Column("cart_id", sa.Text(), nullable=False),
        sa.Column("offer_id", sa.Text(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("price_snapshot", sa.Numeric(12, 2), nullable=True),
        sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")),
        sa.PrimaryKeyConstraint("cart_id", "offer_id", name="pk_cart_items"),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_cart_items_offer", "cart_items", ["offer_id"]) 

    # RLS enable + policies
    op.execute("ALTER TABLE carts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE carts FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY carts_tenant_isolation ON carts
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )

    op.execute("ALTER TABLE cart_items ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE cart_items FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY cart_items_tenant_isolation ON cart_items
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cart_items_tenant_isolation ON cart_items")
    op.execute("DROP POLICY IF EXISTS carts_tenant_isolation ON carts")
    op.execute("ALTER TABLE cart_items DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE carts DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_cart_items_offer", table_name="cart_items")
    op.drop_table("cart_items")
    op.drop_index("ix_carts_guest_token", table_name="carts")
    op.drop_index("ix_carts_user_id", table_name="carts")
    op.drop_table("carts")


