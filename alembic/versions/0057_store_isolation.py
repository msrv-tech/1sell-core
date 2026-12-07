"""Enforce ownership of catalog children, payment records and inbox entries."""

from alembic import op
import sqlalchemy as sa


revision = "0057_store_isolation"
down_revision = "0056_agent_stock_reservations"
branch_labels = None
depends_on = None

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
OWNED_TABLES = ("inbox_jobs", "incoming_events", "idempotency", "idempotency_keys", "email_outbox")
POLICIES = {
    **{table: f"tenant_id = {TENANT}" for table in OWNED_TABLES},
    "exports": f"tenant_id = {TENANT} OR (tenant_id IS NULL AND {TENANT} = 'default')",
    "products": f"tenant_id = {TENANT}",
    "offers": "EXISTS (SELECT 1 FROM products WHERE products.id = offers.product_id)",
    "prices": "EXISTS (SELECT 1 FROM offers WHERE offers.id = prices.offer_id)",
    "stocks": "EXISTS (SELECT 1 FROM offers WHERE offers.id = stocks.offer_id)",
    "payments": (
        f"tenant_id = {TENANT} AND EXISTS (SELECT 1 FROM orders "
        "WHERE orders.id = payments.order_id AND orders.tenant_id = payments.tenant_id)"
    ),
    "payment_events": (
        f"tenant_id = {TENANT} AND EXISTS (SELECT 1 FROM payments "
        "WHERE payments.id = payment_events.payment_id AND payments.tenant_id = payment_events.tenant_id)"
    ),
    "payment_refunds": "EXISTS (SELECT 1 FROM payments WHERE payments.id = payment_refunds.payment_id)",
}


def upgrade() -> None:
    for table in OWNED_TABLES:
        op.add_column(table, sa.Column("tenant_id", sa.Text(), nullable=False, server_default="default"))
    # Before this revision only export jobs carry a server-assigned owner.
    op.execute("""
        UPDATE inbox_jobs SET tenant_id = payload->>'tenant_id'
        WHERE job_type = 'orders_export' AND NULLIF(payload->>'tenant_id', '') IS NOT NULL
    """)
    for table in ("payments", "payment_events"):
        op.add_column(table, sa.Column("tenant_id", sa.Text(), nullable=False, server_default="default"))
    # Migrations run as the schema owner. Restore FORCE before exposing the new schema.
    op.execute("ALTER TABLE orders NO FORCE ROW LEVEL SECURITY")
    op.execute("""
        UPDATE payments SET tenant_id = orders.tenant_id
        FROM orders WHERE orders.id = payments.order_id
    """)
    op.execute("ALTER TABLE orders FORCE ROW LEVEL SECURITY")
    op.execute("""
        UPDATE payment_events SET tenant_id = payments.tenant_id
        FROM payments WHERE payments.id = payment_events.payment_id
    """)
    op.drop_index("uq_payment_events_provider_event_id", table_name="payment_events")
    op.create_index(
        "uq_payment_events_tenant_event", "payment_events", ["tenant_id", "provider_event_id"],
        unique=True, postgresql_where=sa.text("provider_event_id IS NOT NULL"),
    )
    for table in ("idempotency_keys", "email_outbox", "payments", "payment_events"):
        op.alter_column(table, "tenant_id", server_default=sa.text(f"COALESCE({TENANT}, 'default')"))
    op.drop_constraint("idempotency_pkey", "idempotency", type_="primary")
    op.create_primary_key("idempotency_pkey", "idempotency", ["tenant_id", "key"])
    op.drop_constraint("idempotency_keys_key_endpoint_user_id_key", "idempotency_keys", type_="unique")
    op.create_unique_constraint(
        "uq_idempotency_keys_tenant_request", "idempotency_keys", ["tenant_id", "key", "endpoint", "user_id"],
    )
    op.create_index("ix_inbox_jobs_tenant_due", "inbox_jobs", ["tenant_id", "status", "next_run_at"])
    for table, predicate in POLICIES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY store_isolation ON {table} USING ({predicate}) WITH CHECK ({predicate})")


def downgrade() -> None:
    for table in reversed(POLICIES):
        op.execute(f"DROP POLICY store_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_index("uq_payment_events_tenant_event", table_name="payment_events")
    op.create_index(
        "uq_payment_events_provider_event_id", "payment_events", ["provider_event_id"],
        unique=True, postgresql_where=sa.text("provider_event_id IS NOT NULL"),
    )
    for table in ("payment_events", "payments"):
        op.drop_column(table, "tenant_id")
    op.drop_index("ix_inbox_jobs_tenant_due", table_name="inbox_jobs")
    op.drop_constraint("idempotency_pkey", "idempotency", type_="primary")
    op.create_primary_key("idempotency_pkey", "idempotency", ["key"])
    op.drop_constraint("uq_idempotency_keys_tenant_request", "idempotency_keys", type_="unique")
    op.create_unique_constraint(
        "idempotency_keys_key_endpoint_user_id_key", "idempotency_keys", ["key", "endpoint", "user_id"],
    )
    for table in reversed(OWNED_TABLES):
        op.drop_column(table, "tenant_id")
