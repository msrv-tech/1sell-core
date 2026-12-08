from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.db import session_scope
from src.core.payments.connectors.dev import DevPaymentConnector
from src.core.services.agent_stock_cleanup import cleanup_agent_stock_once

from test_agent_checkout import PREFIX, checkout, grant, headers
from test_agent_yookassa_purchase import sandbox_checkout, buy as buy_sandbox


@pytest.fixture
def shops(checkout, monkeypatch):
    client, shop, offer, marker = checkout
    monkeypatch.setenv("AGENT_PAYMENT_PROVIDER", "dev")
    monkeypatch.delenv("AGENT_TENANT_PAYMENT_CONFIG", raising=False)
    other_shop, other_offer = f"other-{shop}", f"other-{offer}"
    product = f"other-{marker}"
    params = {"shop": other_shop, "offer": other_offer, "product": product}
    with session_scope() as session:
        session.execute(text("UPDATE stocks SET qty = 1 WHERE offer_id = :offer"), {"offer": offer})
        session.execute(text("""
            INSERT INTO products (id, external_id, title, tenant_id)
            VALUES (:product, :product, 'Other shop product', :shop)
        """), params)
        session.execute(text("""
            INSERT INTO offers (id, product_id, sku) VALUES (:offer, :product, 'sku-1')
        """), params)
        session.execute(text("""
            INSERT INTO prices (offer_id, price_type, amount, currency)
            VALUES (:offer, 'regular', 19.99, 'EUR')
        """), params)
        session.execute(text("""
            INSERT INTO stocks (offer_id, warehouse_id, qty)
            VALUES (:offer, 'main', 1)
        """), params)

    yield client, f"buyer-123-{marker}", (shop, offer), (other_shop, other_offer)

    for tenant in (shop, other_shop):
        with session_scope(tenant_id=tenant) as session:
            orders = session.scalars(text("""
                SELECT order_id FROM agent_checkout_quotes
                WHERE tenant_id = :tenant AND order_id IS NOT NULL
            """), {"tenant": tenant}).all()
            session.execute(text("DELETE FROM payments WHERE order_id = ANY(:orders)"), {"orders": orders})
            session.execute(text("DELETE FROM order_items WHERE order_id = ANY(:orders)"), {"orders": orders})
            session.execute(text("DELETE FROM orders WHERE id = ANY(:orders)"), {"orders": orders})
    with session_scope() as session:
        session.execute(text("DELETE FROM agent_checkout_quotes WHERE tenant_id = :shop"), params)
        session.execute(text("DELETE FROM agent_checkout_grants WHERE tenant_id = :shop"), params)
        for table in ("stocks", "prices"):
            session.execute(text(f"DELETE FROM {table} WHERE offer_id = :offer"), params)
        session.execute(text("DELETE FROM offers WHERE id = :offer"), params)
        session.execute(text("DELETE FROM products WHERE id = :product"), params)


def prepare(client, shop, buyer_token):
    buyer = headers(shop, buyer_token)
    agent = headers(shop, grant(client, shop, buyer_token))
    quoted = client.post(f"{PREFIX}/quotes", headers=agent, json={"items": [{"sku": "sku-1", "qty": 1}]})
    assert quoted.status_code == 201, quoted.text
    url = f"{PREFIX}/quotes/{quoted.json()['id']}"
    response = client.post(f"{url}/confirm", headers=buyer)
    assert response.status_code == 200, response.text
    return url, agent


def buy(client, prepared, key="purchase"):
    url, agent = prepared
    return client.post(f"{url}/purchase", headers={**agent, "Idempotency-Key": key})


def state(order_id):
    with session_scope() as session:
        return session.execute(text("""
            SELECT hold.state, line.qty, stocks.qty AS physical, hold.tenant_id
            FROM agent_stock_reservations AS hold
            JOIN agent_stock_reservation_items AS line USING (order_id)
            JOIN stocks USING (offer_id, warehouse_id)
            WHERE hold.order_id = :order_id
        """), {"order_id": order_id}).one()


def expire(order_id):
    with session_scope() as session:
        session.execute(text("""
            UPDATE agent_stock_reservations SET expires_at = now() - interval '1 second'
            WHERE order_id = :order_id
        """), {"order_id": order_id})


def assert_public_stock(client, request_headers, product_id, offer_id, quantity):
    detail = client.get(f"/api/v1/catalog/products/{product_id}", headers=request_headers)
    listing = client.get("/api/v1/catalog/offers", headers=request_headers, params={"product_id": product_id})
    assert detail.status_code == 200, detail.text
    assert listing.status_code == 200, listing.text
    for offers in (detail.json()["offers"], listing.json()):
        offer = next(offer for offer in offers if offer["id"] == offer_id)
        assert (offer["available_quantity"], offer["in_stock"]) == (quantity, quantity > 0)
    return detail.headers["ETag"], listing.headers["ETag"]


def test_last_unit_concurrency_repeat_and_shop_isolation(shops):
    client, buyer, (shop, offer), (other_shop, other_offer) = shops
    product = offer.removeprefix("offer-")
    baseline = assert_public_stock(client, {"X-Tenant-Id": shop}, product, offer, 1)
    prepared = [prepare(client, shop, buyer), prepare(client, shop, buyer)]
    other = prepare(client, other_shop, buyer)
    barrier = Barrier(2)

    def start(index):
        barrier.wait(timeout=10)
        return buy(client, prepared[index])

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(start, range(2)))
    assert sorted(result.status_code for result in results) == [200, 409]
    winner = next(i for i, result in enumerate(results) if result.status_code == 200)
    payment = results[winner].json()
    assert buy(client, prepared[winner], "retry").json() == payment
    assert tuple(state(payment["order_id"])) == ("held", 1, 1, shop)
    reserved = assert_public_stock(client, {"X-Tenant-Id": shop}, product, offer, 0)
    assert all(fresh != old for fresh, old in zip(reserved, baseline))
    assert_public_stock(client, {"X-Tenant-Id": other_shop}, f"other-{product}", other_offer, 1)

    imported = client.post("/api/v1/stocks:batch", headers=headers(shop, "integration-key"), json=[
        {"offer_id": offer, "warehouse_id": "main", "qty": 1},
        {"offer_id": offer, "warehouse_id": "secondary", "qty": 9},
    ])
    assert imported.status_code == 200 and imported.json()["succeeded"] == 2, imported.text
    assert buy(client, prepared[1 - winner]).status_code == 409

    event = {"payment_id": payment["payment_id"], "status": "succeeded"}
    webhook = "/api/v1/payments/webhook/dev"
    assert client.post(webhook, headers=headers(other_shop, "integration-key"), json=event).status_code == 404
    assert tuple(state(payment["order_id"])) == ("held", 1, 1, shop)
    for _ in range(2):
        response = client.post(webhook, headers=headers(shop, "integration-key"), json=event)
        assert response.status_code == 200, response.text
    assert tuple(state(payment["order_id"])) == ("consumed", 1, 0, shop)
    assert buy(client, prepared[1 - winner]).status_code == 409
    purchased = buy(client, other)
    assert purchased.status_code == 200, purchased.text
    assert tuple(state(purchased.json()["order_id"])) == ("held", 1, 1, other_shop)


@pytest.mark.parametrize("expired", [False, True])
def test_cancel_or_expire_releases_the_unit(shops, expired):
    client, buyer, (shop, offer), _ = shops
    product = offer.removeprefix("offer-")
    first, second = prepare(client, shop, buyer), prepare(client, shop, buyer)
    result = buy(client, first)
    assert result.status_code == 200, result.text
    payment = result.json()
    integration = headers(shop, "integration-key")
    if expired:
        expire(payment["order_id"])
        assert_public_stock(client, {"X-Tenant-Id": shop}, product, offer, 0)
        cleanup_agent_stock_once()
    else:
        response = client.post(f"/api/v1/payments/intents/{payment['payment_id']}", headers=integration)
        assert response.status_code == 200, response.text

    assert tuple(state(payment["order_id"])) == ("released", 1, 1, shop)
    assert_public_stock(client, {"X-Tenant-Id": shop}, product, offer, 1)
    late = client.post("/api/v1/payments/webhook/dev", headers=integration, json={
        "payment_id": payment["payment_id"], "status": "succeeded",
    })
    assert late.status_code == 200 and late.json()["status"] == "cancelled", late.text
    retry = buy(client, first, "repeat").json()
    assert retry == {**payment, "payment_status": "cancelled", "next_action": None}
    assert buy(client, second).status_code == 200


def test_expiry_before_local_payment_dispatch_releases_stock(shops, monkeypatch):
    client, buyer, (shop, _), _ = shops
    first, second = prepare(client, shop, buyer), prepare(client, shop, buyer)

    def interrupted(*args, **kwargs):
        raise RuntimeError("interrupted dispatch")

    with monkeypatch.context() as patch:
        patch.setattr(DevPaymentConnector, "create_intent", interrupted)
        response = buy(TestClient(client.app, raise_server_exceptions=False), first)
        assert response.status_code == 500
    url, agent = first
    pending = client.get(f"{url}/purchase", headers=agent).json()
    assert pending["payment_status"] == "pending"
    expire(pending["order_id"])

    retry = buy(client, first, "repeat")
    assert retry.status_code == 200 and retry.json() == {**pending, "payment_status": "cancelled"}
    assert tuple(state(pending["order_id"])) == ("expired", 1, 1, shop)
    assert buy(client, second).status_code == 200


@pytest.mark.parametrize(("provider_status", "status", "stock_state", "physical"), [
    ("canceled", "cancelled", "released", 3),
    ("succeeded", "succeeded", "consumed", 1),
])
def test_expiry_reconciles_sandbox_payment(sandbox_checkout, provider_status, status, stock_state, physical):
    client, buyer, agent, url, calls, _, controls = sandbox_checkout
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    started = buy_sandbox(client, url, agent)
    assert started.status_code == 200, started.text
    payment = started.json()
    expire(payment["order_id"])

    controls["fail_read"] = True
    assert client.get(f"{url}/purchase", headers=buyer).json() == payment
    assert ("GET", "/v3/payments/provider-123") in calls
    assert state(payment["order_id"]).state == "held"

    controls["fail_read"] = False
    controls["read_override"] = {"status": provider_status}
    result = client.get(f"{url}/purchase", headers=buyer)
    assert result.status_code == 200 and result.json()["payment_status"] == status, result.text
    assert tuple(state(payment["order_id"]))[:3] == (stock_state, 2, physical)


def test_lost_sandbox_create_response_keeps_expired_stock_held(sandbox_checkout):
    client, buyer, agent, url, _, attempts, controls = sandbox_checkout
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    controls["lose_response"] = True
    assert buy_sandbox(client, url, agent).status_code == 503
    pending = client.get(f"{url}/purchase", headers=buyer).json()
    assert pending["payment_status"] == "pending"
    expire(pending["order_id"])

    cleanup_agent_stock_once()
    assert buy_sandbox(client, url, agent, "retry").json() == pending
    assert len(attempts) == 1
    assert state(pending["order_id"]).state == "held"
