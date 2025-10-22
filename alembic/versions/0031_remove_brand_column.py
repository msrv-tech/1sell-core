"""Remove brand column from products table

Revision ID: 0031_remove_brand_column
Revises: 0030_refresh_tokens_table
Create Date: 2025-10-22 03:32:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '0031_remove_brand_column'
down_revision = '0030_refresh_tokens_table'
branch_labels = None
depends_on = None


def upgrade():
    """Remove brand column from products table"""
    op.drop_column('products', 'brand')


def downgrade():
    """Restore brand column to products table"""
    op.add_column('products', sa.Column('brand', sa.VARCHAR(), nullable=True))
