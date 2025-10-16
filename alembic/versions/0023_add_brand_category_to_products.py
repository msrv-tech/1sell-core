"""Add brand and category to products table

Revision ID: 0023_add_brand_category_to_products
Revises: 0022_add_images_videos_to_offers
Create Date: 2025-10-16 08:58:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0023_brand_category"
down_revision = "0022_add_images_videos_to_offers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("brand", sa.String(), nullable=True))
    op.add_column("products", sa.Column("category", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("products", "category")
    op.drop_column("products", "brand")
