from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.db import session_scope
from src.core.payments.connectors.dev import DevPaymentConnector

from test_agent_checkout import PREFIX, checkout, grant, headers


@pytest.fixture
def purchase(checkout):
    client, shop, offer, marker = checkout
    buyer_token = f"buyer-123-{marker}"
    buyer = headers(shop, buyer_token)
    catalog = client.get(
        "/api/v1/catalog/products", params={"q": "Test product", "price_max": 20},
        headers={"X-Tenant-Id": shop},
    )
    assert catalog.status_code == 200, catalog.text
    assert [product["id"] for product in catalog.json()] == [marker]

    detail = client.get(
        f"/api/v1/catalog/products/{catalog.json()[0]['id']}", headers={"X-Tenant-Id": shop},
    )
    assert detail.status_code == 200, detail.text
    selected = next(item for item in detail.json()["offers"] if item["price"]["currency"] == "EUR")
    assert selected["id"] == offer

    agent = headers(shop, grant(client, shop, buyer_token))
    quoted = client.post(f"{PREFIX}/quotes", headers=agent, json={
        "items": [{"offer_id": selected["id"], "qty": "2"}],
    })
    assert quoted.status_code == 201, quoted.text
    terms = quoted.json()
    url = f"{PREFIX}/quotes/{terms['id']}"
    yield client, shop, offer, marker, buyer, agent, url

    with session_scope() as session:
        session.execute(text("SELECT set_config('app.tenant_id', :shop, true)"), {"shop": shop})
        order_id = session.scalar(
            text("SELECT order_id FROM agent_checkout_quotes WHERE id = :id"), {"id": terms["id"]},
        )
        if order_id is not None:
            params = {"order": order_id}
            for table, field in (("payments", "order_id"), ("order_items", "order_id"), ("orders", "id")):
                session.execute(text(f"DELETE FROM {table} WHERE {field} = :order"), params)



def test_agent_purchase_end_to_end(purchase):
    client, shop, offer, marker, buyer, agent, url = purchase
    endpoint = f"{url}/purchase"
    first_headers = {**agent, "Idempotency-Key": "purchase"}
    assert client.post(endpoint, headers=agent).status_code == 422
    assert client.post(endpoint, headers=first_headers).status_code == 409
    confirmed = client.post(f"{url}/confirm", headers=buyer)
    assert confirmed.status_code == 200, confirmed.text

    def buy(key):
        return client.post(endpoint, headers={**agent, "Idempotency-Key": key})

    with ThreadPoolExecutor(max_workers=2) as executor:
        initial, concurrent = list(executor.map(buy, ("purchase", "parallel")))
    assert initial.status_code == 200, initial.text
    assert concurrent.status_code == 200, concurrent.text
    payment = initial.json()
    assert concurrent.json() == payment
    assert payment["payment_status"] == "requires_action"
    assert payment["next_action"]["type"] == "redirect"
    assert client.get(endpoint, headers=buyer).json() == payment
    assert client.get(endpoint, headers=agent).json() == payment
    assert client.get(endpoint, headers=headers(shop, f"buyer-456-{marker}")).status_code == 404
    other_grant = grant(client, shop, buyer["Authorization"].removeprefix("Bearer "))
    assert client.get(endpoint, headers=headers(shop, other_grant)).status_code == 404
    assert client.get(endpoint, headers={**buyer, "X-Tenant-Id": "default"}).status_code == 404
    assert client.post(endpoint, headers={**buyer, "Idempotency-Key": "purchase"}).status_code == 401

    webhook_headers = headers(shop, "integration-key")
    duplicate = client.post(
        "/api/v1/payments/intents", headers=webhook_headers,
        json={"order_id": payment["order_id"], "amount": "39.98", "currency": "EUR"},
    )
    assert duplicate.status_code == 400
    webhook = client.post(
        "/api/v1/payments/webhook/dev", headers=webhook_headers,
        json={"payment_id": payment["payment_id"], "status": "succeeded"},
    )
    assert webhook.status_code == 200, webhook.text
    paid = {**payment, "payment_status": "succeeded", "next_action": None}
    assert client.get(endpoint, headers=buyer).json() == paid
    assert buy("purchase").json() == paid
    assert buy("another-key").json() == paid
    with session_scope() as session:
        session.execute(text("SELECT set_config('app.tenant_id', :shop, true)"), {"shop": shop})
        params = {"order": paid["order_id"]}
        order = session.execute(text("""
            SELECT status, total, tenant_id, user_id FROM orders WHERE id = :order
        """), params).one()
        assert tuple(order) == ("paid", Decimal("39.98"), shop, "123")
        assert session.execute(text("""
            SELECT amount, currency FROM payments WHERE order_id = :order
        """), params).one() == (Decimal("39.98"), "EUR")
        assert session.execute(text("""
            SELECT offer_id, qty, price FROM order_items WHERE order_id = :order
        """), params).one() == (offer, Decimal("2"), Decimal("19.99"))


def test_purchase_rejects_price_change_after_confirmation(purchase):
    client, _, offer, _, buyer, agent, url = purchase
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    with session_scope() as session:
        session.execute(text("UPDATE prices SET amount = 25 WHERE offer_id = :offer"), {"offer": offer})
    endpoint = f"{url}/purchase"
    rejected = client.post(endpoint, headers={**agent, "Idempotency-Key": "changed-price"})
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "quote_changed"
    assert client.get(endpoint, headers=buyer).status_code == 404


def test_recovers_same_order_and_payment_after_dispatch_failure(purchase, monkeypatch):
    client, _, _, _, buyer, agent, url = purchase
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    endpoint = f"{url}/purchase"

    create_intent = DevPaymentConnector.create_intent
    dispatched = []

    def interrupted(connector, **kwargs):
        result = create_intent(connector, **kwargs)
        dispatched.append((kwargs["order_id"], kwargs["payment_id"], result.provider_intent_id))
        if len(dispatched) == 1:
            raise RuntimeError("interrupted dispatch")
        return result

    monkeypatch.setattr(DevPaymentConnector, "create_intent", interrupted)
    failure = TestClient(client.app, raise_server_exceptions=False).post(
        endpoint, headers={**agent, "Idempotency-Key": "first"},
    )
    assert failure.status_code == 500
    pending = client.get(endpoint, headers=buyer).json()
    assert pending["payment_status"] == "pending"
    retry = client.post(endpoint, headers={**agent, "Idempotency-Key": "retry"})
    assert retry.status_code == 200, retry.text
    assert retry.json()["order_id"] == pending["order_id"]
    assert retry.json()["payment_id"] == pending["payment_id"]
    assert retry.json()["payment_status"] == "requires_action"
    assert len(dispatched) == 2 and dispatched[0] == dispatched[1]


def test_dev_webhook_rejects_foreign_provider_and_production(purchase, monkeypatch):
    client, shop, _, _, buyer, agent, url = purchase
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    endpoint = f"{url}/purchase"
    request_headers = {**agent, "Idempotency-Key": "dev-only"}
    monkeypatch.setenv("ENV", "production")
    assert client.post(endpoint, headers=request_headers).status_code == 503
    assert client.get(endpoint, headers=buyer).status_code == 404

    monkeypatch.setenv("ENV", "test")
    started = client.post(endpoint, headers=request_headers)
    assert started.status_code == 200, started.text
    payment = started.json()
    webhook = "/api/v1/payments/webhook/dev"
    webhook_headers = headers(shop, "integration-key")
    event = {"payment_id": payment["payment_id"], "status": "succeeded"}
    monkeypatch.setenv("ENV", "production")
    assert client.post(webhook, headers=webhook_headers, json=event).status_code == 400
    assert client.get(endpoint, headers=buyer).json() == payment

    monkeypatch.setenv("ENV", "test")
    with session_scope() as session:
        session.execute(text("UPDATE payments SET provider = 'another' WHERE id = :id"), {"id": payment["payment_id"]})
    assert client.post(webhook, headers=webhook_headers, json=event).status_code == 404
    assert client.get(endpoint, headers=buyer).json() == payment
