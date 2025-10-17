"""Add hierarchical categories

Revision ID: 0025_hierarchical_categories
Revises: 0024_product_types
Create Date: 2025-01-17 04:30:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0025_hierarchical_categories"
down_revision = "0024_product_types"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаем таблицу иерархических категорий
    op.create_table(
        "categories",
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("parent_id", sa.String(64), nullable=True),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, default=0),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("level", sa.Integer(), nullable=False, default=0),  # Уровень в иерархии
        sa.Column("path", sa.String(512), nullable=True),  # Путь в дереве (например: /clothing/mens/shoes)
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["parent_id"], ["categories.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("code"),
        sa.Index("idx_categories_parent_id", "parent_id"),
        sa.Index("idx_categories_path", "path"),
        sa.Index("idx_categories_level", "level"),
    )
    
    # Добавляем поле category_id в таблицу products (заменяем строковое поле category)
    # Сначала создаем новое поле
    op.add_column("products", sa.Column("category_id", sa.String(64), nullable=True))
    
    # Создаем внешний ключ
    op.create_foreign_key(
        "products_category_id_fkey",
        "products", "categories",
        ["category_id"], ["id"],
        ondelete="SET NULL"
    )
    
    # Создаем индекс для быстрого поиска по категории
    op.create_index("idx_products_category_id", "products", ["category_id"])


def downgrade() -> None:
    # Удаляем индекс и внешний ключ
    op.drop_index("idx_products_category_id", "products")
    op.drop_constraint("products_category_id_fkey", "products", type_="foreignkey")
    op.drop_column("products", "category_id")
    
    # Удаляем таблицу категорий
    op.drop_table("categories")
