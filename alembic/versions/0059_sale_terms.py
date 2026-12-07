"""Store shop sale terms, acceptance history and order delivery."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0059_sale_terms"
down_revision = "0058_hosting_periods"
branch_labels = None
depends_on = None

TABLES = ("store_sale_terms", "sale_terms_acceptances", "order_deliveries")


def upgrade() -> None:
    op.create_unique_constraint("uq_orders_tenant_id", "orders", ["tenant_id", "id"])
    op.create_unique_constraint(
        "uq_agent_quotes_tenant_id", "agent_checkout_quotes", ["tenant_id", "id"],
    )
    op.create_table(
        "store_sale_terms",
        sa.Column("tenant_id", sa.Text(), primary_key=True),
        sa.Column("version", sa.String(100), nullable=False),
        sa.Column("document_url", sa.Text(), nullable=False),
        sa.CheckConstraint("btrim(version) <> ''", name="ck_store_sale_terms_version"),
        sa.CheckConstraint("document_url LIKE 'https://_%'", name="ck_store_sale_terms_url"),
    )
    op.create_table(
        "sale_terms_acceptances",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("order_id", sa.String(64)),
        sa.Column("quote_id", sa.String(32)),
        sa.Column("version", sa.String(100), nullable=False),
        sa.Column("document_url", sa.Text(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_hash", sa.String(64)),
        sa.CheckConstraint(
            "(order_id IS NULL) <> (quote_id IS NULL)", name="ck_sale_terms_acceptance_subject",
        ),
        sa.UniqueConstraint("tenant_id", "order_id", name="uq_sale_terms_acceptance_order"),
        sa.UniqueConstraint("tenant_id", "quote_id", name="uq_sale_terms_acceptance_quote"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "order_id"], ["orders.tenant_id", "orders.id"], ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "quote_id"],
            ["agent_checkout_quotes.tenant_id", "agent_checkout_quotes.id"], ondelete="CASCADE",
        ),
    )
    op.create_table(
        "order_deliveries",
        sa.Column("tenant_id", sa.Text(), primary_key=True),
        sa.Column("order_id", sa.String(64), primary_key=True),
        sa.Column("shipping_address_id", sa.BigInteger()),
        sa.Column("shipping", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "order_id"], ["orders.tenant_id", "orders.id"], ondelete="CASCADE",
        ),
    )
    for table in TABLES:
        predicate = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY store_isolation ON {table} USING ({predicate}) WITH CHECK ({predicate})")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
    op.drop_constraint("uq_agent_quotes_tenant_id", "agent_checkout_quotes", type_="unique")
    op.drop_constraint("uq_orders_tenant_id", "orders", type_="unique")
