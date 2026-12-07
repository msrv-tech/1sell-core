from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.api import billing
from src.core.app import create_app
from src.core.db import session_scope

from test_agent_purchase import checkout, purchase


PREFIX = "/internal/v1/billing/tenants"


@pytest.fixture
def operator(monkeypatch):
    token = f"operator-{uuid4().hex}"
    monkeypatch.setenv("BILLING_ADMIN_TOKEN", token)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def register_tenant():
    registered = []

    def register(tenant_id):
        with session_scope() as session:
            session.execute(text("INSERT INTO tenants (id, name) VALUES (:id, :id)"), {"id": tenant_id})
        registered.append(tenant_id)

    yield register

    for tenant_id in registered:
        with session_scope(tenant_id=tenant_id) as session:
            session.execute(text("DELETE FROM orders WHERE tenant_id = :id AND id LIKE 'billing-%'"), {"id": tenant_id})
            session.execute(text("DELETE FROM tenants WHERE id = :id"), {"id": tenant_id})


def test_operator_token_required(monkeypatch, operator):
    monkeypatch.setenv("API_KEYS", "integration-key:readwrite")
    with TestClient(create_app()) as client:
        for headers in ({}, {"Authorization": "Bearer integration-key"}, {"Authorization": "Bearer buyer-token"}):
            assert client.get(f"{PREFIX}/default", headers=headers).status_code == 401
            assert client.put(f"{PREFIX}/default/plan", headers=headers, json={"plan": "pro"}).status_code == 401
        assert client.get(f"{PREFIX}/-invalid", headers=operator).status_code == 422
        assert client.put(f"{PREFIX}/default/plan", headers=operator, json={"plan": "unknown"}).status_code == 422

        monkeypatch.delenv("BILLING_ADMIN_TOKEN")
        assert client.get(f"{PREFIX}/default", headers=operator).status_code == 401
        assert client.put(f"{PREFIX}/default/plan", headers=operator, json={"plan": "pro"}).status_code == 401


def test_plan_persistence_and_utc_usage(monkeypatch, operator, register_tenant):
    class DecemberClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2025, 12, 31, 23, 59, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(billing, "datetime", DecemberClock)
    shop, other, missing = (uuid4().hex for _ in range(3))
    register_tenant(shop)
    register_tenant(other)
    monkeypatch.setenv("TEST_TENANT_ID", other)
    timestamps = [
        ("2025-11-30T23:59:59.999999Z", "agent"),
        ("2025-12-01T00:00:00Z", "web"),
        ("2025-12-31T23:59:59.999999Z", "agent"),
        ("2026-01-01T00:00:00Z", "agent"),
    ]
    for tenant_id, rows in ((shop, timestamps), (other, timestamps[2:3])):
        with session_scope(tenant_id=tenant_id) as session:
            session.execute(text("""
                INSERT INTO orders (id, tenant_id, status, channel, created_at)
                VALUES (:id, :tenant, 'new', :channel, :created_at)
            """), [
                {"id": f"billing-{uuid4().hex}", "tenant": tenant_id, "channel": channel,
                 "created_at": datetime.fromisoformat(timestamp)}
                for timestamp, channel in rows
            ])

    with TestClient(create_app()) as client:
        spoofed = {**operator, "X-Tenant-Id": other}
        free = client.get(f"{PREFIX}/{shop}", headers=spoofed)
        assert free.status_code == 200, free.text
        assert free.json()["plan"] == "free"
        assert free.json()["orders_per_month_limit"] == 300
        update = client.put(f"{PREFIX}/{shop}/plan", headers=spoofed, json={"plan": "pro"})
        assert update.status_code == 200, update.text
        assert update.json() == {"tenant_id": shop, "plan": "pro"}
        assert client.put(f"{PREFIX}/{missing}/plan", headers=operator, json={"plan": "pro"}).status_code == 404
        with session_scope() as session:
            assert session.scalar(text("SELECT id FROM tenants WHERE id = :id"), {"id": missing}) is None

    with TestClient(create_app()) as restarted:
        response = restarted.get(f"{PREFIX}/{shop}", headers=spoofed)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["tenant_id"] == shop
        assert report["plan"] == "pro"
        assert report["orders_per_month_limit"] == 5000
        assert datetime.fromisoformat(report["period"]["start"]) == datetime(2025, 12, 1, tzinfo=timezone.utc)
        assert datetime.fromisoformat(report["period"]["end"]) == datetime(2026, 1, 1, tzinfo=timezone.utc)
        assert report["usage"] == {"orders_created": 2, "agent_orders_created": 1}
        foreign = restarted.get(f"{PREFIX}/{other}", headers={**operator, "X-Tenant-Id": shop})
        assert foreign.status_code == 200, foreign.text
        assert foreign.json()["plan"] == "free"
        assert foreign.json()["usage"] == {"orders_created": 1, "agent_orders_created": 1}
        assert restarted.put(f"{PREFIX}/{shop}/plan", headers=operator, json={"plan": "enterprise"}).status_code == 200
        enterprise = restarted.get(f"{PREFIX}/{shop}", headers=operator).json()
        assert enterprise["plan"] == "enterprise"
        assert enterprise["orders_per_month_limit"] is None


def test_purchase_exceeds_reference_limit_and_counts_once(register_tenant, purchase, operator, monkeypatch):
    monkeypatch.setenv("AGENT_PAYMENT_PROVIDER", "dev")
    monkeypatch.setenv("ENV", "test")
    client, shop, _, _, buyer, agent, quote_url = purchase
    register_tenant(shop)
    for credentials in (buyer, agent):
        assert client.get(f"{PREFIX}/{shop}", headers=credentials).status_code == 401
    update = client.put(f"{PREFIX}/{shop}/plan", headers=operator, json={"plan": "free"})
    assert update.status_code == 200, update.text
    with session_scope(tenant_id=shop) as session:
        session.execute(text("""
            INSERT INTO orders (id, tenant_id, status, channel, created_at)
            SELECT :prefix || CAST(n AS text), :tenant, 'new', 'web', CURRENT_TIMESTAMP
            FROM generate_series(1, 300) AS n
        """), {"prefix": f"billing-{shop}-", "tenant": shop})

    assert client.post(f"{quote_url}/confirm", headers=buyer).status_code == 200
    purchase_url = f"{quote_url}/purchase"
    first = client.post(purchase_url, headers={**agent, "Idempotency-Key": "first"})
    assert first.status_code == 200, first.text
    repeated = client.post(purchase_url, headers={**agent, "Idempotency-Key": "retry"})
    assert repeated.status_code == 200, repeated.text
    assert repeated.json() == first.json()
    report = client.get(f"{PREFIX}/{shop}", headers=operator)
    assert report.status_code == 200, report.text
    assert report.json()["usage"] == {"orders_created": 301, "agent_orders_created": 1}
