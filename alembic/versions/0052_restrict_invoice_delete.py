"""Preserve hosting invoices when a tenant is retired."""

from alembic import op


revision = "0052_restrict_invoice_delete"
down_revision = "0051_hosting_invoices"
branch_labels = None
depends_on = None

CONSTRAINT = "hosting_invoices_tenant_id_fkey"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "hosting_invoices", type_="foreignkey")
    op.create_foreign_key(CONSTRAINT, "hosting_invoices", "tenants", ["tenant_id"], ["id"], ondelete="RESTRICT")


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "hosting_invoices", type_="foreignkey")
    op.create_foreign_key(CONSTRAINT, "hosting_invoices", "tenants", ["tenant_id"], ["id"], ondelete="CASCADE")
