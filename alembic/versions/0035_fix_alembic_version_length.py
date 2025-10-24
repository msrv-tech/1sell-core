"""fix alembic version length early

Revision ID: 0035_fix_alembic_version_length
Revises: 0034_add_description_md_to_products_and_offers
Create Date: 2025-10-24 10:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0035_fix_alembic_version_length'
down_revision = '0034_add_description_md_to_products_and_offers'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Увеличиваем размер поля version_num в таблице alembic_version
    # Это нужно сделать рано, чтобы избежать ошибок с длинными revision ID
    connection = op.get_bind()
    
    # Проверяем текущий размер поля
    result = connection.execute("""
        SELECT character_maximum_length 
        FROM information_schema.columns 
        WHERE table_name = 'alembic_version' AND column_name = 'version_num'
    """).fetchone()
    
    if result and result[0] < 128:
        # Если поле меньше 128 символов, увеличиваем его
        op.execute("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)")


def downgrade() -> None:
    # Не делаем downgrade, так как это может сломать систему
    pass
