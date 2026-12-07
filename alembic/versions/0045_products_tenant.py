"""Scope product external IDs to their tenant."""

from alembic import op
import sqlalchemy as sa


revision = "0045_products_tenant"
down_revision = "0044a_payment_proxy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("tenant_id", sa.Text(), nullable=False, server_default="default"),
    )
    op.create_unique_constraint(
        "uq_products_tenant_external_id", "products", ["tenant_id", "external_id"]
    )
    op.drop_constraint("products_external_id_key", "products", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint("products_external_id_key", "products", ["external_id"])
    op.drop_constraint("uq_products_tenant_external_id", "products", type_="unique")
    op.drop_column("products", "tenant_id")
