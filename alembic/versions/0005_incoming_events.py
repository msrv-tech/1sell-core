"""incoming_events table

Revision ID: 0005_incoming_events
Revises: 0004_api_keys
Create Date: 2025-10-07
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0005_incoming_events"
down_revision = "0004_api_keys"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incoming_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("received_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_incoming_events_received_at", "incoming_events", ["received_at"])


def downgrade() -> None:
    op.drop_index("ix_incoming_events_received_at", table_name="incoming_events")
    op.drop_table("incoming_events")


