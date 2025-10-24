"""fix alembic version length before long revisions

Revision ID: 0033_fix_alembic_version_length
Revises: 0033_add_attributes_to_products
Create Date: 2025-10-24 11:00:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = "0033a"
down_revision = "0033_add_attributes_to_products"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Пустая миграция - просто пропускаем
    pass


def downgrade() -> None:
    # Не делаем downgrade
    pass
