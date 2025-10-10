"""email_outbox table for outgoing emails

Revision ID: 0015_email_outbox
Revises: 0014_user_sessions
Create Date: 2025-10-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0015_email_outbox"
down_revision = "0014_user_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_outbox",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("to_email", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("locale", sa.Text(), nullable=False),
        sa.Column("template", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("sent_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_email_outbox_created", "email_outbox", ["created_at"]) 


def downgrade() -> None:
    op.drop_index("ix_email_outbox_created", table_name="email_outbox")
    op.drop_table("email_outbox")



