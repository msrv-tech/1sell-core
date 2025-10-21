"""Update users table for OTP-only mode support

Revision ID: 0029_update_users_table
Revises: 0028_email_otps_table
Create Date: 2025-10-21 03:25:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0029_update_users_table"
down_revision = "0028_email_otps_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Обновляем таблицу users для поддержки OTP-only режима"""
    
    # Делаем password_hash nullable для поддержки OTP-only пользователей
    op.alter_column("users", "password_hash", nullable=True)
    
    # Добавляем поле email_confirmed_at для отслеживания подтверждения email
    op.add_column("users", sa.Column("email_confirmed_at", sa.TIMESTAMP(timezone=True), nullable=True))
    
    # Обновляем существующих пользователей - если is_confirmed = true, устанавливаем email_confirmed_at
    op.execute("""
        UPDATE users 
        SET email_confirmed_at = created_at 
        WHERE is_confirmed = true
    """)


def downgrade() -> None:
    """Откат изменений таблицы users"""
    
    # Удаляем поле email_confirmed_at
    op.drop_column("users", "email_confirmed_at")
    
    # Возвращаем password_hash как NOT NULL (устанавливаем пустую строку для существующих NULL значений)
    op.execute("UPDATE users SET password_hash = '' WHERE password_hash IS NULL")
    op.alter_column("users", "password_hash", nullable=False)
