"""add_access_tokens_table

Revision ID: 0035
Revises: 0034
Create Date: 2025-10-23 03:50:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0035_add_access_tokens_table'
down_revision = '0034_add_description_md_to_products_and_offers'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаем таблицу access_tokens
    op.create_table('access_tokens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash')
    )
    
    # Создаем индексы
    op.create_index('ix_access_tokens_token_hash', 'access_tokens', ['token_hash'])
    op.create_index('ix_access_tokens_user_id', 'access_tokens', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_access_tokens_user_id', table_name='access_tokens')
    op.drop_index('ix_access_tokens_token_hash', table_name='access_tokens')
    op.drop_table('access_tokens')
