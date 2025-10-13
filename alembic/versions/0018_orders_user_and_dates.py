from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0018_orders_user_and_dates"
down_revision = "0017_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("user_id", sa.String(length=64), nullable=True))
    # Индекс для фильтраций по пользователю и датам
    op.create_index("ix_orders_user_id", "orders", ["user_id"])
    # updated_at уже есть; убедимся, что есть индекс (безопасно создать, если нет)
    op.create_index("ix_orders_updated_at", "orders", ["updated_at"], if_not_exists=True)  # type: ignore[arg-type]


def downgrade() -> None:
    try:
        op.drop_index("ix_orders_updated_at", table_name="orders")
    except Exception:
        pass
    op.drop_index("ix_orders_user_id", table_name="orders")
    op.drop_column("orders", "user_id")


