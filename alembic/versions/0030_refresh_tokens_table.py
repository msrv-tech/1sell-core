"""refresh_tokens table with token family support

Revision ID: 0030_refresh_tokens_table
Revises: 0029_update_users_table
Create Date: 2025-10-21 03:30:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0030_refresh_tokens_table"
down_revision = "0029_update_users_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Создаем таблицу refresh_tokens с поддержкой семейств токенов"""
    
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False, unique=True),
        sa.Column("family_id", sa.Text(), nullable=False),  # Для ротации токенов
        sa.Column("revoked_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    
    # Индексы для быстрого поиска
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])
    
    # Индекс для активных токенов (без WHERE условия для совместимости)
    op.create_index("ix_refresh_tokens_active", "refresh_tokens", ["user_id", "expires_at"])


def downgrade() -> None:
    """Удаляем таблицу refresh_tokens"""
    
    op.drop_index("ix_refresh_tokens_active", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_expires_at", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
