"""oauth_accounts table for social logins

Revision ID: 0013_oauth_accounts
Revises: 0012_users_email
Create Date: 2025-10-10
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0013_oauth_accounts"
down_revision = "0012_users_email"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "oauth_accounts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("provider", sa.Text(), nullable=False),  # e.g., google
        sa.Column("subject", sa.Text(), nullable=False),  # provider user id
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_oauth_accounts_provider_subject", "oauth_accounts", ["provider", "subject"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_oauth_accounts_provider_subject", table_name="oauth_accounts")
    op.drop_table("oauth_accounts")



