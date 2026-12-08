"""Persist shop checkout settings and snapshot them on acceptance."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0065_shop_sale_settings"
down_revision = "0064_yookassa_receipts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("store_sale_terms", "sale_terms_acceptances"):
        op.add_column(table, sa.Column("settings", JSONB, nullable=True))


def downgrade() -> None:
    for table in ("sale_terms_acceptances", "store_sale_terms"):
        op.drop_column(table, "settings")
