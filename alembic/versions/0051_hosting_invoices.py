"""Record hosting invoices and their manually confirmed receipts."""

from alembic import op
import sqlalchemy as sa


revision = "0051_hosting_invoices"
down_revision = "0050_hosting_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hosting_invoices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_number", sa.String(128), nullable=False),
        sa.Column("plan", sa.String(10), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="RUB"),
        sa.Column("amount_kopecks", sa.BigInteger(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bank_operation_id", sa.String(128)),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("tenant_id", "external_number", name="uq_hosting_invoice_external_number"),
        sa.UniqueConstraint("bank_operation_id", name="uq_hosting_invoice_bank_operation"),
        sa.CheckConstraint("plan IN ('pro', 'enterprise')", name="ck_hosting_invoice_paid_plan"),
        sa.CheckConstraint("currency = 'RUB' AND amount_kopecks > 0", name="ck_hosting_invoice_amount"),
        sa.CheckConstraint("period_start < period_end", name="ck_hosting_invoice_period"),
        sa.CheckConstraint(
            "(bank_operation_id IS NULL) = (paid_at IS NULL)", name="ck_hosting_invoice_receipt"
        ),
    )
    op.execute("ALTER TABLE hosting_invoices ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hosting_invoices FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY hosting_invoices_tenant ON hosting_invoices
        USING (tenant_id = current_setting('app.tenant_id', true))
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true))
    """)


def downgrade() -> None:
    op.drop_table("hosting_invoices")
