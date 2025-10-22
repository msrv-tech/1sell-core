"""Add GIN index on offers.attributes for fast filtering

Revision ID: 0032_add_gin_index_attributes
Revises: 0031_remove_brand_column
Create Date: 2025-10-22 03:35:00.000000

"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '0032_add_gin_index_attributes'
down_revision = '0031_remove_brand_column'
branch_labels = None
depends_on = None


def upgrade():
    """Add GIN index on offers.attributes for fast JSONB operations"""
    # Создаем GIN индекс для быстрых операций с JSONB
    op.execute("CREATE INDEX IF NOT EXISTS ix_offers_attributes_gin ON offers USING gin (attributes)")


def downgrade():
    """Remove GIN index on offers.attributes"""
    op.execute("DROP INDEX IF EXISTS ix_offers_attributes_gin")
