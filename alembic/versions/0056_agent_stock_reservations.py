"""Track stock held for agent orders."""

from alembic import op
import sqlalchemy as sa


revision = "0056_agent_stock_reservations"
down_revision = "0055_tenant_payment_config"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_stock_reservations",
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(10), nullable=False, server_default="held"),
        sa.Column("dispatch_started", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("state IN ('held', 'consumed', 'released', 'expired')"),
    )
    op.create_index(
        "ix_agent_stock_due", "agent_stock_reservations", ["expires_at"],
        postgresql_where=sa.text("state = 'held'"),
    )
    op.create_table(
        "agent_stock_reservation_items",
        sa.Column("order_id", sa.String(64), sa.ForeignKey("agent_stock_reservations.order_id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("warehouse_id", sa.String(64), primary_key=True),
        sa.Column("offer_id", sa.String(64), primary_key=True),
        sa.Column("qty", sa.Numeric(12, 3), nullable=False),
        sa.CheckConstraint("qty > 0"),
    )
    op.create_index(
        "ix_agent_stock_item_location", "agent_stock_reservation_items", ["warehouse_id", "offer_id"],
    )


def downgrade() -> None:
    op.drop_table("agent_stock_reservation_items")
    op.drop_table("agent_stock_reservations")
