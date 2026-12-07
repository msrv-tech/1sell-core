"""Add tenant-scoped seller memberships and single-use invitations."""

import sqlalchemy as sa
from alembic import op

revision = "0060_seller_memberships"
down_revision = "0059_sale_terms"
branch_labels = None
depends_on = None

TABLES = ("seller_memberships", "seller_invitations")


def upgrade() -> None:
    op.create_table(
        "seller_memberships",
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("role IN ('owner', 'staff')", name="ck_seller_membership_role"),
        sa.CheckConstraint("role = 'staff' OR revoked_at IS NULL", name="ck_seller_owner_active"),
    )
    op.create_index("ix_seller_memberships_user", "seller_memberships", ["user_id"])
    op.create_index(
        "uq_seller_memberships_owner", "seller_memberships", ["tenant_id"], unique=True,
        postgresql_where=sa.text("role = 'owner'"),
    )
    op.create_table(
        "seller_invitations",
        sa.Column("tenant_id", sa.Text(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("role IN ('owner', 'staff')", name="ck_seller_invitation_role"),
    )

    tenant = "NULLIF(current_setting('app.tenant_id', true), '')"
    for table in TABLES:
        predicate = f"tenant_id = {tenant}"
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY store_isolation ON {table} USING ({predicate}) WITH CHECK ({predicate})")

    # The account-wide listing runs with an empty tenant and a transaction-local user id.
    op.execute(f"""
        CREATE POLICY seller_own_memberships ON seller_memberships FOR SELECT
        USING (
            {tenant} IS NULL AND revoked_at IS NULL
            AND user_id = NULLIF(current_setting('app.seller_user_id', true), '')::bigint
        )
    """)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
