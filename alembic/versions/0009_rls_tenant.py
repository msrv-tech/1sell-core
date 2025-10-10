"""RLS with tenant_id for orders and order_items

Revision ID: 0009_rls_tenant
Revises: 0008_perf_indexes
Create Date: 2025-10-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0009_rls_tenant"
down_revision = "0008_perf_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # add tenant_id columns
    op.add_column("orders", sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")))
    op.add_column("order_items", sa.Column("tenant_id", sa.Text(), nullable=False, server_default=sa.text("'default'")))

    # enable RLS and policies
    op.execute("ALTER TABLE orders ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE orders FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY orders_tenant_isolation ON orders
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )

    op.execute("ALTER TABLE order_items ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE order_items FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY order_items_tenant_isolation ON order_items
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS order_items_tenant_isolation ON order_items")
    op.execute("DROP POLICY IF EXISTS orders_tenant_isolation ON orders")
    op.execute("ALTER TABLE order_items DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE orders DISABLE ROW LEVEL SECURITY")
    op.drop_column("order_items", "tenant_id")
    op.drop_column("orders", "tenant_id")


