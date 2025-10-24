"""increase alembic version length

Revision ID: 0040_increase_alembic_version_length
Revises: 0039_guest_order_access
Create Date: 2025-10-24 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0040_increase_alembic_version_length'
down_revision = '0040_guest_order_access'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Увеличиваем размер поля version_num в таблице alembic_version
    # Сначала проверяем текущий размер поля
    connection = op.get_bind()
    result = connection.execute("""
        SELECT character_maximum_length 
        FROM information_schema.columns 
        WHERE table_name = 'alembic_version' AND column_name = 'version_num'
    """).fetchone()
    
    if result and result[0] < 128:
        # Если поле меньше 128 символов, увеличиваем его
        op.execute("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)")


def downgrade() -> None:
    # Возвращаем обратно к 32 символам
    op.execute("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(32)")
