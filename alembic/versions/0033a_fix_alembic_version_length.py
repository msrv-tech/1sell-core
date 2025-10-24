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
    # Увеличиваем размер поля version_num в таблице alembic_version
    # Это нужно сделать рано, чтобы избежать ошибок с длинными revision ID
    connection = op.get_bind()

    # Проверяем текущий размер поля
    result = connection.execute(
        """
        SELECT character_maximum_length 
        FROM information_schema.columns 
        WHERE table_name = 'alembic_version' AND column_name = 'version_num'
    """
    ).fetchone()

    if result and result[0] < 128:
        # Если поле меньше 128 символов, увеличиваем его
        op.execute(
            "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)"
        )


def downgrade() -> None:
    # Не делаем downgrade, так как это может сломать систему
    pass
