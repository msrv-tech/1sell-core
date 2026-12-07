"""Store optional fields from offer and price imports."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0046_offer_batch_fields"
down_revision = "0045_products_tenant"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("offers", sa.Column("barcode", sa.Text()))
    op.add_column("offers", sa.Column("dimensions", JSONB()))
    op.add_column("offers", sa.Column("weight", sa.Float()))
    op.add_column("prices", sa.Column("vat", sa.Float()))
    op.add_column("prices", sa.Column("valid_from", sa.DateTime(timezone=True)))
    op.add_column("prices", sa.Column("valid_to", sa.DateTime(timezone=True)))


def downgrade() -> None:
    for column in ("valid_to", "valid_from", "vat"):
        op.drop_column("prices", column)
    for column in ("weight", "dimensions", "barcode"):
        op.drop_column("offers", column)
