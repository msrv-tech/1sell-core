"""Store optional agent grant limits and buyer revocations."""

from alembic import op
import sqlalchemy as sa


revision = "0053_agent_grant_controls"
down_revision = "0052_restrict_invoice_delete"
branch_labels = None
depends_on = None

TABLE = "agent_checkout_grants"
CONSTRAINT = "ck_agent_checkout_grants_amount_currency"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("max_amount", sa.Numeric(12, 2)))
    op.add_column(TABLE, sa.Column("currency", sa.String(3)))
    op.add_column(TABLE, sa.Column("revoked_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        CONSTRAINT, TABLE,
        "(max_amount IS NULL AND currency IS NULL) OR "
        "(max_amount IS NOT NULL AND max_amount BETWEEN 0 AND 9999999999.99 "
        "AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')",
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.drop_column(TABLE, "revoked_at")
    op.drop_column(TABLE, "currency")
    op.drop_column(TABLE, "max_amount")
