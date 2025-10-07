"""inbox_jobs table

Revision ID: 0006_inbox_jobs
Revises: 0005_incoming_events
Create Date: 2025-10-07
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0006_inbox_jobs"
down_revision = "0005_incoming_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inbox_jobs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("next_run_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_inbox_jobs_due", "inbox_jobs", ["status", "next_run_at"]) 


def downgrade() -> None:
    op.drop_index("ix_inbox_jobs_due", table_name="inbox_jobs")
    op.drop_table("inbox_jobs")


