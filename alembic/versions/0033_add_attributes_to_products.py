"""Add attributes column to products table

Revision ID: 0033_add_attributes_to_products
Revises: 0032_add_gin_index_attributes
Create Date: 2025-10-22 03:45:00.000000

"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '0033_add_attributes_to_products'
down_revision = '0032_add_gin_index_attributes'
branch_labels = None
depends_on = None


def upgrade():
    """Add attributes column to products table"""
    op.execute("ALTER TABLE products ADD COLUMN attributes JSONB DEFAULT '{}'::jsonb")


def downgrade():
    """Remove attributes column from products table"""
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS attributes")
