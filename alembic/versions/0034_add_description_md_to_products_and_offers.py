"""add_description_md_to_products_and_offers

Revision ID: 0034_add_description_md_to_products_and_offers
Revises: 0033_add_attributes_to_products
Create Date: 2025-10-22 07:58:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0034_add_description_md_to_products_and_offers'
down_revision = '0033_add_attributes_to_products'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле description_md в таблицу products
    op.add_column('products', sa.Column('description_md', sa.Text(), nullable=True))
    
    # Добавляем поле description_md в таблицу offers
    op.add_column('offers', sa.Column('description_md', sa.Text(), nullable=True))


def downgrade() -> None:
    # Удаляем поле description_md из таблицы offers
    op.drop_column('offers', 'description_md')
    
    # Удаляем поле description_md из таблицы products
    op.drop_column('products', 'description_md')
