"""Add images and videos to offers table

Revision ID: 0022_add_images_videos_to_offers
Revises: 0021_add_images_to_products
Create Date: 2025-10-15 14:50:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0022_add_images_videos_to_offers"
down_revision = "0021_add_images_to_products"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("offers", sa.Column("images", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("offers", sa.Column("videos", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column("offers", "videos")
    op.drop_column("offers", "images")
