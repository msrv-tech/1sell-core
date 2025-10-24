"""fix alembic version length early

Revision ID: 0035_fix_alembic_version_length
Revises: 0034_add_description_md_to_products_and_offers
Create Date: 2025-10-24 10:30:00.000000

"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "0035a"
down_revision = '0034a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Пустая миграция - просто пропускаем
    pass


def downgrade() -> None:
    # Не делаем downgrade
    pass
