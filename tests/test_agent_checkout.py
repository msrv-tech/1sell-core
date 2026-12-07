from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.app import create_app
from src.core.db import session_scope
from src.core.repositories.access_tokens import AccessTokensRepository


PREFIX = "/api/v1/agent-checkout"


@pytest.fixture
def checkout(monkeypatch):
    monkeypatch.delenv("TEST_TENANT_ID", raising=False)
    monkeypatch.setenv("API_KEYS", "integration-key:readwrite")
    marker = uuid4().hex
    shop = f"shop-{marker}"
    offer = f"offer-{marker}"
    expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
    with session_scope() as session:
        tokens = AccessTokensRepository(session)
        for buyer in (123, 456):
            tokens.create(buyer, f"buyer-{buyer}-{marker}", expiry)
        tokens.create(123, f"expired-{marker}", expiry - timedelta(hours=1))
        session.execute(text("""
            INSERT INTO products (id, external_id, title, tenant_id)
            VALUES (:id, :id, 'Test product', :shop)
        """), {"id": marker, "shop": shop})
        for offer_id, sku, currency in ((offer, "sku-1", "EUR"), (f"alt-{marker}", "sku-2", "RUB")):
            params = {"product": marker, "offer": offer_id, "sku": sku, "currency": currency}
            session.execute(text("INSERT INTO offers (id, product_id, sku) VALUES (:offer, :product, :sku)"), params)
            session.execute(text("""
                INSERT INTO prices (offer_id, price_type, amount, currency)
                VALUES (:offer, 'regular', 19.99, :currency)
            """), params)
            session.execute(text("INSERT INTO stocks (offer_id, warehouse_id, qty) VALUES (:offer, 'main', 3)"), params)

    with TestClient(create_app()) as client:
        yield client, shop, offer, marker

    with session_scope() as session:
        fields = {"shop": shop, "product": marker, "ids": [offer, f"alt-{marker}"], "other_shop": f"other-{shop}"}
        for query in (
            "DELETE FROM agent_checkout_quotes WHERE tenant_id = :shop",
            "DELETE FROM agent_checkout_grants WHERE tenant_id IN (:shop, :other_shop)",
            "DELETE FROM stocks WHERE offer_id = ANY(:ids)",
            "DELETE FROM prices WHERE offer_id = ANY(:ids)",
            "DELETE FROM offers WHERE product_id = :product",
            "DELETE FROM products WHERE id = :product",
        ):
            session.execute(text(query), fields)


def headers(shop, token):
    return {"X-Tenant-Id": shop, "Authorization": f"Bearer {token}"}


def grant(client, shop, buyer_token):
    response = client.post(f"{PREFIX}/grants", headers=headers(shop, buyer_token))
    assert response.status_code == 201, response.text
    return response.json()["agent_token"]


def quote(client, shop, agent_token):
    response = client.post(f"{PREFIX}/quotes", headers=headers(shop, agent_token), json={
        "items": [{"sku": "sku-1", "qty": "1.5"}, {"sku": "sku-1", "qty": "0.5"}],
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_quote_and_confirm_with_core_identity(checkout):
    client, shop, offer, marker = checkout
    buyer_token = f"buyer-123-{marker}"
    agent_token = grant(client, shop, buyer_token)
    with session_scope() as session:
        stored = session.execute(text("""
            SELECT token_hash FROM agent_checkout_grants WHERE tenant_id = :shop
        """), {"shop": shop}).scalar_one()
    assert stored == sha256(agent_token.encode()).hexdigest()

    terms = quote(client, shop, agent_token)
    assert terms["buyer_id"] == 123
    assert terms["tenant_id"] == shop
    assert terms["fulfillment_method"] == "pickup"
    assert terms["currency"] == "EUR"
    assert terms["status"] == "pending"
    assert [(item["offer_id"], Decimal(item["qty"])) for item in terms["items"]] == [(offer, Decimal(2))]
    assert terms["subtotal"] == terms["total"] == "39.98"
    assert terms["delivery"] == terms["discount"] == terms["fees"] == "0.00"
    url = f"{PREFIX}/quotes/{terms['id']}"
    assert client.get(url, headers=headers(shop, agent_token)).json() == terms
    buyer = {**headers(shop, buyer_token), "X-User-Id": "456"}
    assert client.get(url, headers=buyer).json() == terms
    confirmed = client.post(f"{url}/confirm", headers=buyer)
    assert confirmed.status_code == 200
    assert confirmed.json() == {**terms, "status": "confirmed", "confirmed_at": confirmed.json()["confirmed_at"]}
    assert confirmed.json()["confirmed_at"]
    assert client.get(url, headers=headers(shop, agent_token)).json() == confirmed.json()
    assert client.post(f"{url}/confirm", headers=buyer).json() == confirmed.json()


def test_store_ownership_and_token_roles(checkout):
    client, shop, offer, marker = checkout
    buyer_token = f"buyer-123-{marker}"
    agent_token = grant(client, shop, buyer_token)
    other_agent = grant(client, shop, buyer_token)
    terms = quote(client, shop, agent_token)
    url = f"{PREFIX}/quotes/{terms['id']}"
    spoofed = {"X-Tenant-Id": shop, "X-User-Id": "123"}
    assert client.post(f"{PREFIX}/grants", headers=spoofed).status_code == 401
    assert client.post(f"{PREFIX}/grants", headers=headers(shop, "integration-key")).status_code == 401
    assert client.post(f"{PREFIX}/grants", headers=headers(shop, agent_token)).status_code == 401
    assert client.post(f"{url}/confirm", headers=spoofed).status_code == 401
    assert client.post(f"{url}/confirm", headers=headers(shop, agent_token)).status_code == 401
    assert client.get(url, headers=headers(shop, other_agent)).status_code == 404
    foreign_buyer = {**headers(shop, f"buyer-456-{marker}"), "X-User-Id": "123"}
    assert client.get(url, headers=foreign_buyer).status_code == 404
    assert client.post(f"{url}/confirm", headers=foreign_buyer).status_code == 404
    assert client.get(url, headers=headers("default", buyer_token)).status_code == 404
    body = {"items": [{"offer_id": offer, "qty": 1}]}
    for shop_id, token in ((shop, buyer_token), ("default", agent_token)):
        assert client.post(f"{PREFIX}/quotes", headers=headers(shop_id, token), json=body).status_code == 401
    other_shop = f"other-{shop}"
    foreign_agent = grant(client, other_shop, buyer_token)
    foreign_quote = client.post(f"{PREFIX}/quotes", headers=headers(other_shop, foreign_agent), json=body)
    assert foreign_quote.status_code == 422
    assert foreign_quote.json()["error"]["code"] == "offer_not_found"


def test_expiration(checkout):
    client, shop, _, marker = checkout
    buyer = headers(shop, f"buyer-123-{marker}")
    assert client.post(f"{PREFIX}/grants", headers=headers(shop, f"expired-{marker}")).status_code == 401
    agent_token = grant(client, shop, f"buyer-123-{marker}")
    terms = quote(client, shop, agent_token)
    url = f"{PREFIX}/quotes/{terms['id']}"
    with session_scope() as session:
        session.execute(text("""
            UPDATE agent_checkout_quotes SET expires_at = now() WHERE id = :id
        """), {"id": terms["id"]})
    assert client.get(url, headers=buyer).status_code == 410
    assert client.get(url, headers=headers(shop, agent_token)).status_code == 410
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 410
    with session_scope() as session:
        session.execute(text("""
            UPDATE agent_checkout_grants SET expires_at = now() WHERE token_hash = :hash
        """), {"hash": sha256(agent_token.encode()).hexdigest()})
    assert client.get(url, headers=headers(shop, agent_token)).status_code == 401
    rejected = client.post(f"{PREFIX}/quotes", headers=headers(shop, agent_token), json={
        "items": [{"sku": "sku-1", "qty": 1}],
    })
    assert rejected.status_code == 401


@pytest.mark.parametrize("change", [
    "UPDATE prices SET amount = 20 WHERE offer_id = :offer",
    "UPDATE prices SET currency = 'RUB' WHERE offer_id = :offer",
    "UPDATE prices SET valid_to = now() WHERE offer_id = :offer",
    "UPDATE stocks SET qty = 1 WHERE offer_id = :offer",
])
def test_confirm_rejects_changed_terms(checkout, change):
    client, shop, offer, marker = checkout
    buyer_token = f"buyer-123-{marker}"
    terms = quote(client, shop, grant(client, shop, buyer_token))
    url = f"{PREFIX}/quotes/{terms['id']}"
    with session_scope() as session:
        session.execute(text(change), {"offer": offer})
    response = client.post(f"{url}/confirm", headers=headers(shop, buyer_token))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "quote_changed"
    assert client.get(url, headers=headers(shop, buyer_token)).json() == terms


def test_quote_checks_currency_stock_and_client_amounts(checkout):
    client, shop, offer, marker = checkout
    agent = headers(shop, grant(client, shop, f"buyer-123-{marker}"))
    for items, code in (
        ([{"sku": "sku-1", "qty": 1}, {"sku": "sku-2", "qty": 1}], "currency_mismatch"),
        ([{"sku": "sku-1", "qty": 2}, {"offer_id": offer, "qty": 2}], "insufficient_stock"),
        ([{"sku": "sku-1", "qty": 1, "unit_price": 1}], "validation_error"),
    ):
        result = client.post(f"{PREFIX}/quotes", headers=agent, json={"items": items})
        assert result.status_code == 422
        assert result.json()["error"]["code"] == code


def test_checkout_openapi():
    paths = create_app().openapi()["paths"]
    for path, method, schemes, success, errors in (
        ("/grants", "post", ["buyerBearer"], "201", {"401"}),
        ("/quotes", "post", ["agentBearer"], "201", {"401", "422"}),
        ("/quotes/{quote_id}", "get", ["buyerBearer", "agentBearer"], "200", {"401", "404", "410"}),
        ("/quotes/{quote_id}/confirm", "post", ["buyerBearer"], "200", {"401", "404", "409", "410"}),
    ):
        operation = paths[PREFIX + path][method]
        assert operation["security"] == [{scheme: []} for scheme in schemes]
        assert operation["responses"][success]["content"]["application/json"]["schema"]["$ref"]
        assert errors <= operation["responses"].keys()
