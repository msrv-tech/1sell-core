"""Persist hosting receipt amounts, plan assignment history and notifications."""

from alembic import op
import sqlalchemy as sa


revision = "0058_hosting_periods"
down_revision = "0057_store_isolation"
branch_labels = None
depends_on = None

TENANT = "tenant_id = current_setting('app.tenant_id', true)"


def upgrade() -> None:
    op.add_column("hosting_invoices", sa.Column("received_kopecks", sa.BigInteger()))
    op.execute("ALTER TABLE hosting_invoices NO FORCE ROW LEVEL SECURITY")
    # Earlier receipts were recorded only after an exact amount match.
    op.execute("UPDATE hosting_invoices SET received_kopecks = amount_kopecks WHERE paid_at IS NOT NULL")
    op.execute("ALTER TABLE hosting_invoices FORCE ROW LEVEL SECURITY")
    op.create_check_constraint(
        "ck_hosting_invoice_received",
        "hosting_invoices",
        "(paid_at IS NULL AND received_kopecks IS NULL) OR "
        "(paid_at IS NOT NULL AND received_kopecks IS NOT NULL AND received_kopecks = amount_kopecks)",
    )
    op.create_index(
        "ix_hosting_paid_periods", "hosting_invoices", ["tenant_id", "period_start", "period_end"],
        postgresql_where=sa.text("paid_at IS NOT NULL"),
    )
    op.create_table(
        "hosting_plan_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("previous_plan", sa.String(10)),
        sa.Column("plan", sa.String(10), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("clock_timestamp()")),
    )
    op.execute("""
        INSERT INTO hosting_plan_history (id, tenant_id, plan)
        SELECT CAST(md5(tenant_id) AS uuid), tenant_id, plan FROM tenant_hosting_plans
    """)
    op.create_index("ix_hosting_plan_history_tenant", "hosting_plan_history", ["tenant_id", "changed_at"])
    op.create_table(
        "hosting_notifications",
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("kind", sa.Text(), primary_key=True),
        sa.Column("reference", sa.Text(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("clock_timestamp()")),
    )
    for table in ("hosting_plan_history", "hosting_notifications"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_tenant ON {table} USING ({TENANT}) WITH CHECK ({TENANT})")


def downgrade() -> None:
    op.drop_table("hosting_notifications")
    op.drop_table("hosting_plan_history")
    op.drop_index("ix_hosting_paid_periods", table_name="hosting_invoices")
    op.drop_constraint("ck_hosting_invoice_received", "hosting_invoices", type_="check")
    op.drop_column("hosting_invoices", "received_kopecks")
