"""Normalize offers attributes JSONB data

Revision ID: 0027_normalize_offers_attributes
Revises: 0026_add_attributes_to_offers
Create Date: 2025-10-18 02:12:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '0027_normalize_offers_attributes'
down_revision = '0026_add_attributes_to_offers'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Нормализует JSONB данные в таблице offers:
    - Преобразует JSON строки в JSONB объекты
    - Обновляет GIN индекс для эффективных фасетов
    """
    
    # Обновляем все записи, где attributes содержит JSON строку
    # Преобразуем JSON строку в JSONB объект через #>> '{}'
    op.execute("""
        UPDATE offers 
        SET attributes = (attributes #>> '{}')::jsonb
        WHERE jsonb_typeof(attributes) = 'string'
    """)
    
    # Пересоздаем GIN индекс для оптимальной производительности фасетов
    op.drop_index('ix_offers_attributes', table_name='offers')
    op.create_index(
        'ix_offers_attributes', 
        'offers', 
        ['attributes'], 
        postgresql_using='gin'
    )


def downgrade() -> None:
    """
    Откат нормализации (преобразуем обратно в JSON строки)
    """
    
    # Преобразуем JSONB объекты обратно в JSON строки
    op.execute("""
        UPDATE offers 
        SET attributes = attributes::text::jsonb
        WHERE jsonb_typeof(attributes) = 'object'
    """)
    
    # Пересоздаем индекс
    op.drop_index('ix_offers_attributes', table_name='offers')
    op.create_index(
        'ix_offers_attributes', 
        'offers', 
        ['attributes'], 
        postgresql_using='gin'
    )
