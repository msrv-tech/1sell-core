"""Add attributes JSONB to offers table

Revision ID: 0026_add_attributes_to_offers
Revises: 0025_hierarchical_categories
Create Date: 2025-10-18 01:35:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '0026_add_attributes_to_offers'
down_revision = '0025_hierarchical_categories'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add attributes JSONB column to offers table
    op.add_column('offers', sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'))
    
    # Create GIN index for efficient JSONB queries
    op.create_index('ix_offers_attributes', 'offers', ['attributes'], postgresql_using='gin')


def downgrade() -> None:
    # Drop index first
    op.drop_index('ix_offers_attributes', table_name='offers')
    
    # Drop column
    op.drop_column('offers', 'attributes')
