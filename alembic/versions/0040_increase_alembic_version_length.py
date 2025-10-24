"""increase alembic version length

Revision ID: 0040_increase_alembic_version_length
Revises: 0039_guest_order_access
Create Date: 2025-10-24 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0040_increase_alembic_version_length'
down_revision = '0039_guest_order_access'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Увеличиваем размер поля version_num в таблице alembic_version
    op.alter_column('alembic_version', 'version_num',
                   existing_type=sa.VARCHAR(length=32),
                   type_=sa.VARCHAR(length=128),
                   existing_nullable=False)


def downgrade() -> None:
    # Возвращаем обратно к 32 символам
    op.alter_column('alembic_version', 'version_num',
                   existing_type=sa.VARCHAR(length=128),
                   type_=sa.VARCHAR(length=32),
                   existing_nullable=False)
