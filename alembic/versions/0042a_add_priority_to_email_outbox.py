"""add priority to email_outbox

Revision ID: 0042a
Revises: 0041a
Create Date: 2025-01-27 12:00:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0042a"
down_revision = "0041a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле priority для приоритета писем
    # 1 = высокий приоритет (OTP коды должны отправляться сразу)
    # 10 = обычный приоритет (по умолчанию)
    op.add_column(
        "email_outbox",
        sa.Column("priority", sa.Integer(), nullable=False, server_default="10"),
    )
    
    # Создаем индекс для быстрого поиска высокоприоритетных неотправленных писем
    op.create_index(
        "ix_email_outbox_priority_sent",
        "email_outbox",
        ["priority", "sent_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_email_outbox_priority_sent", table_name="email_outbox")
    op.drop_column("email_outbox", "priority")

