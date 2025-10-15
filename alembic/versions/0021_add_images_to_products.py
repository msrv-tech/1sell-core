"""add images to products

Revision ID: 0021_add_images_to_products
Revises: 0020_coupons
Create Date: 2025-10-15 10:56:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0021_add_images_to_products'
down_revision = '0020_coupons'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле images в таблицу products
    op.add_column('products', sa.Column('images', sa.JSON(), nullable=True))


def downgrade() -> None:
    # Удаляем поле images из таблицы products
    op.drop_column('products', 'images')
