"""Persist scoped agent grants and immutable checkout quotes."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0047_agent_checkout"
down_revision = "0046_offer_batch_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_checkout_grants",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("buyer_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "agent_checkout_quotes",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("grant_id", sa.String(32), sa.ForeignKey("agent_checkout_grants.id"), nullable=False),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("buyer_id", sa.Integer(), nullable=False),
        sa.Column("terms", JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("agent_checkout_quotes")
    op.drop_table("agent_checkout_grants")
