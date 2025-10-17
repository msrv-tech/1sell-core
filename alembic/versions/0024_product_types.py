"""Add product types and attribute definitions

Revision ID: 0024_product_types
Revises: 0023_brand_category
Create Date: 2025-01-17 02:15:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0024_product_types"
down_revision = "0023_brand_category"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаем таблицу типов продуктов
    op.create_table(
        "product_types",
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    
    # Создаем таблицу определений атрибутов
    op.create_table(
        "attribute_definitions",
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("product_type_id", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(16), nullable=False),  # product или offer
        sa.Column("type", sa.String(16), nullable=False),  # string, number, enum, boolean, ref
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("required", sa.Boolean(), nullable=False, default=False),
        sa.Column("facetable", sa.Boolean(), nullable=False, default=False),
        sa.Column("unit", sa.String(32), nullable=True),
        sa.Column("enum_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["product_type_id"], ["product_types.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("product_type_id", "code"),
    )
    
    # Создаем таблицу осей вариантов (variant_axes)
    op.create_table(
        "product_type_variant_axes",
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("product_type_id", sa.String(64), nullable=False),
        sa.Column("attribute_code", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["product_type_id"], ["product_types.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("product_type_id", "attribute_code"),
    )
    
    # Добавляем поле product_type_id в таблицу products
    op.add_column("products", sa.Column("product_type_id", sa.String(64), nullable=True))
    op.create_foreign_key(
        "products_product_type_id_fkey",
        "products", "product_types",
        ["product_type_id"], ["id"],
        ondelete="SET NULL"
    )


def downgrade() -> None:
    # Удаляем внешний ключ и колонку product_type_id из products
    op.drop_constraint("products_product_type_id_fkey", "products", type_="foreignkey")
    op.drop_column("products", "product_type_id")
    
    # Удаляем таблицы
    op.drop_table("product_type_variant_axes")
    op.drop_table("attribute_definitions")
    op.drop_table("product_types")
