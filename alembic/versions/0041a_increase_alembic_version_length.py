"""increase alembic version length

Revision ID: 0040_increase_alembic_version_length
Revises: 0039_guest_order_access
Create Date: 2025-10-24 10:00:00.000000

"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "0041a"
down_revision = '0040a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Пустая миграция - просто пропускаем
    pass


def downgrade() -> None:
    # Не делаем downgrade
    pass
