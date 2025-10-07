from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0003_orders_total"
down_revision = "0002_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("total", sa.Numeric(12, 2), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "total")


