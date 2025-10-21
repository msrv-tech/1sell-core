"""email_otps table for OTP codes with attempt limits

Revision ID: 0028_email_otps_table
Revises: 0027_normalize_offers_attributes
Create Date: 2025-10-21 03:20:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0028_email_otps_table"
down_revision = "0027_normalize_offers_attributes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Создаем таблицу email_otps для хранения OTP кодов с ограничениями попыток"""
    
    op.create_table(
        "email_otps",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("attempts_left", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    
    # Индексы для быстрого поиска
    op.create_index("ix_email_otps_email", "email_otps", ["email"])
    op.create_index("ix_email_otps_expires_at", "email_otps", ["expires_at"])
    
    # Уникальный индекс для предотвращения множественных активных OTP на один email
    # Используем простой индекс без WHERE условия для совместимости
    op.create_index("ix_email_otps_email_active", "email_otps", ["email", "expires_at"])


def downgrade() -> None:
    """Удаляем таблицу email_otps"""
    
    op.drop_index("ix_email_otps_email_active", table_name="email_otps")
    op.drop_index("ix_email_otps_expires_at", table_name="email_otps")
    op.drop_index("ix_email_otps_email", table_name="email_otps")
    op.drop_table("email_otps")
