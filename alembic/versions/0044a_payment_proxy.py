"""payment proxy schema

Revision ID: 0044a_payment_proxy
Revises: 0043a_user_addresses
Create Date: 2025-11-07
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.dialects import postgresql


revision = "0044a_payment_proxy"
down_revision = "0043a_user_addresses"
branch_labels = None
depends_on = None


PAYMENT_STATUS_VALUES = (
    "created",
    "pending",
    "requires_action",
    "succeeded",
    "failed",
    "cancelled",
    "refunded",
)

REFUND_STATUS_VALUES = (
    "created",
    "pending",
    "succeeded",
    "failed",
)


def upgrade() -> None:
    # payments table extensions
    op.add_column("payments", sa.Column("currency", sa.String(length=3), nullable=True))
    op.add_column("payments", sa.Column("provider", sa.String(length=64), nullable=True))
    op.add_column(
        "payments",
        sa.Column("provider_intent_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column("client_secret", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "provider_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "payments",
        sa.Column(
            "next_action",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )

    # Ensure timestamps are not null moving forward
    op.alter_column(
        "payments",
        "updated_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("CURRENT_TIMESTAMP"),
    )

    conn = op.get_bind()

    # Backfill new columns with sensible defaults
    conn.execute(
        text(
            """
            UPDATE payments
            SET
                currency = COALESCE(currency, 'RUB'),
                provider = COALESCE(provider, 'dev'),
                metadata = '{}'::jsonb,
                provider_payload = COALESCE(provider_payload, '{}'::jsonb),
                updated_at = COALESCE(updated_at, created_at)
            """
        )
    )

    # Normalize legacy statuses to the new state machine
    conn.execute(text("UPDATE payments SET status = 'pending' WHERE status = 'processing'"))
    conn.execute(text("UPDATE payments SET status = 'succeeded' WHERE status = 'paid'"))
    conn.execute(text("UPDATE payments SET status = 'failed' WHERE status = 'payment_failed'"))

    # Apply NOT NULL constraints now that we have defaults
    op.alter_column(
        "payments",
        "currency",
        existing_type=sa.String(length=3),
        nullable=False,
    )
    op.alter_column(
        "payments",
        "provider",
        existing_type=sa.String(length=64),
        nullable=False,
    )

    # Add check constraint for known statuses
    op.create_check_constraint(
        "ck_payments_status_valid",
        "payments",
        sa.text(
            "status = ANY (ARRAY['created','pending','requires_action','succeeded','failed','cancelled','refunded'])"
        ),
    )

    # New indexes for lookups
    op.create_index(
        "ix_payments_provider_intent",
        "payments",
        ["provider", "provider_intent_id"],
    )
    op.create_index("ix_payments_created_at", "payments", ["created_at"])

    # payment_events table
    op.create_table(
        "payment_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "payment_id",
            sa.String(length=64),
            sa.ForeignKey("payments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("provider_event_id", sa.String(length=128), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index(
        "ix_payment_events_payment_id_created_at",
        "payment_events",
        ["payment_id", "created_at"],
    )
    op.create_index(
        "uq_payment_events_provider_event_id",
        "payment_events",
        ["provider_event_id"],
        unique=True,
        postgresql_where=sa.text("provider_event_id IS NOT NULL"),
    )

    # payment_refunds table
    op.create_table(
        "payment_refunds",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "payment_id",
            sa.String(length=64),
            sa.ForeignKey("payments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="RUB"),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_refund_id", sa.String(length=128), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_check_constraint(
        "ck_payment_refunds_status_valid",
        "payment_refunds",
        sa.text("status = ANY (ARRAY['created','pending','succeeded','failed'])"),
    )
    op.create_index(
        "ix_payment_refunds_payment_id",
        "payment_refunds",
        ["payment_id", "created_at"],
    )
    op.create_index(
        "ix_payment_refunds_provider_refund",
        "payment_refunds",
        ["provider_refund_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_payment_refunds_provider_refund", table_name="payment_refunds")
    op.drop_index("ix_payment_refunds_payment_id", table_name="payment_refunds")
    op.drop_constraint("ck_payment_refunds_status_valid", "payment_refunds", type_="check")
    op.drop_table("payment_refunds")

    op.drop_index("uq_payment_events_provider_event_id", table_name="payment_events")
    op.drop_index("ix_payment_events_payment_id_created_at", table_name="payment_events")
    op.drop_table("payment_events")

    op.drop_index("ix_payments_created_at", table_name="payments")
    op.drop_index("ix_payments_provider_intent", table_name="payments")
    op.drop_constraint("ck_payments_status_valid", "payments", type_="check")

    op.alter_column(
        "payments",
        "provider",
        existing_type=sa.String(length=64),
        nullable=True,
    )
    op.alter_column(
        "payments",
        "currency",
        existing_type=sa.String(length=3),
        nullable=True,
    )
    op.alter_column(
        "payments",
        "updated_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
        server_default=None,
    )

    op.drop_column("payments", "provider_payload")
    op.drop_column("payments", "next_action")
    op.drop_column("payments", "metadata")
    op.drop_column("payments", "client_secret")
    op.drop_column("payments", "provider_intent_id")
    op.drop_column("payments", "provider")
    op.drop_column("payments", "currency")

