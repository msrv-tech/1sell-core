from uuid import uuid4

from sqlalchemy import text

from src.core.db import session_scope
from src.core.services.ttl_cleanup import cleanup_carts_once


def test_cleanup_removes_expired_cart_and_keeps_fresh_cart():
    tenant_id = f"cart-ttl-test-{uuid4().hex}"
    expired_id = str(uuid4())
    fresh_id = str(uuid4())

    with session_scope(tenant_id=tenant_id) as session:
        session.execute(
            text(
                """
                INSERT INTO carts (id, tenant_id, updated_at)
                VALUES
                    (:expired_id, :tenant_id, CURRENT_TIMESTAMP - INTERVAL '8 days'),
                    (:fresh_id, :tenant_id, CURRENT_TIMESTAMP - INTERVAL '6 days')
                """
            ),
            {"expired_id": expired_id, "fresh_id": fresh_id, "tenant_id": tenant_id},
        )

        assert cleanup_carts_once(session, ttl_days=7) == 1
        remaining_ids = session.scalars(
            text("SELECT id FROM carts WHERE tenant_id = :tenant_id"),
            {"tenant_id": tenant_id},
        ).all()
        assert remaining_ids == [fresh_id]
        session.rollback()
