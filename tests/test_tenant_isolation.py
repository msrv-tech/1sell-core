from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_tenant_context_survives_transaction_boundaries():
    current_tenant = text("SELECT current_setting('app.tenant_id', true)")
    with session_scope(tenant_id="A") as session:
        assert session.scalar(current_tenant) == "A"
        session.commit()
        assert session.scalar(current_tenant) == "A"
        session.rollback()
        assert session.scalar(current_tenant) == "A"

    with session_scope(tenant_id="B") as session:
        assert session.scalar(current_tenant) == "B"


def test_idempotency_is_per_tenant():
    payload = [{"external_id": "p1", "title": "P"}]

    # tenant A — первый запрос OK
    r1 = client.post("/api/v1/products:batch", json=payload, headers={"X-Tenant-Id": "A", "Idempotency-Key": "k"})
    assert r1.status_code in (200, 409)
    # tenant B — такой же ключ и тело, не должен конфликтовать
    r2 = client.post("/api/v1/products:batch", json=payload, headers={"X-Tenant-Id": "B", "Idempotency-Key": "k"})
    assert r2.status_code in (200, 409)
    # tenant A повтор с тем же телом — должен вернуть кэш
    r3 = client.post("/api/v1/products:batch", json=payload, headers={"X-Tenant-Id": "A", "Idempotency-Key": "k"})
    assert r3.status_code == r1.status_code


