from contextlib import contextmanager

from sqlalchemy import text
import pytest

from src.core.api import agent_checkout
from src.core.db import session_scope
from src.core.payments.connectors.dev import DevPaymentConnector
from src.core.repositories.agent_checkout import AgentCheckoutRepository

from test_agent_checkout import PREFIX, checkout, headers
from test_agent_purchase import purchase


def issue(client, buyer, **limits):
    response = client.post(f"{PREFIX}/grants", headers=buyer, json=limits)
    assert response.status_code == 201, response.text
    return response.json()


def quote_request(client, agent, qty=2, sku="sku-1"):
    return client.post(f"{PREFIX}/quotes", headers=agent, json={
        "items": [{"sku": sku, "qty": qty}],
    })


def grant_id_for_quote(url):
    with session_scope() as session:
        return session.execute(text("""
            SELECT grant_id FROM agent_checkout_quotes WHERE id = :id
        """), {"id": url.rsplit("/", 1)[-1]}).scalar_one()


def test_quote_enforces_grant_amount_and_currency(checkout):
    client, shop, _, marker = checkout
    buyer = headers(shop, f"buyer-123-{marker}")
    grant = issue(client, buyer, max_amount="39.98", currency="EUR")
    agent = headers(shop, grant["agent_token"])

    allowed = quote_request(client, agent)
    assert allowed.status_code == 201, allowed.text
    assert allowed.json()["total"] == "39.98"
    over = quote_request(client, agent, qty=3)
    assert over.status_code == 422
    assert over.json()["error"]["code"] == "grant_limit_exceeded"
    wrong_currency = quote_request(client, agent, qty=1, sku="sku-2")
    assert wrong_currency.status_code == 422
    assert wrong_currency.json()["error"]["code"] == "grant_currency_mismatch"

    with session_scope() as session:
        assert session.scalar(text("""
            SELECT count(*) FROM agent_checkout_quotes WHERE grant_id = :id
        """), {"id": grant["id"]}) == 1


def test_purchase_checks_limit_before_reserving_order(purchase):
    client, shop, _, _, buyer, agent, url = purchase
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    with session_scope() as session:
        session.execute(text("""
            UPDATE agent_checkout_grants SET max_amount = 39.97, currency = 'EUR'
            WHERE id = :id AND tenant_id = :shop
        """), {"id": grant_id_for_quote(url), "shop": shop})

    rejected = client.post(f"{url}/purchase", headers={**agent, "Idempotency-Key": "limit"})
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "grant_limit_exceeded"
    assert client.get(f"{url}/purchase", headers=buyer).status_code == 404


def test_only_grant_owner_can_revoke_and_block_new_work(purchase):
    client, shop, _, marker, buyer, agent, url = purchase
    revoke = f"{PREFIX}/grants/{grant_id_for_quote(url)}/revoke"
    endpoint = f"{url}/purchase"
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    assert client.post(revoke, headers=agent).status_code == 401
    assert client.post(revoke, headers=headers(shop, f"buyer-456-{marker}")).status_code == 404
    assert client.post(revoke, headers={**buyer, "X-Tenant-Id": "default"}).status_code == 404
    for _ in range(2):
        assert client.post(revoke, headers=buyer).status_code == 204
    assert quote_request(client, agent).status_code == 401
    assert client.post(endpoint, headers={**agent, "Idempotency-Key": "revoked"}).status_code == 401
    assert client.get(endpoint, headers=buyer).status_code == 404


def test_buyer_can_reread_completed_purchase_after_revocation(purchase):
    client, shop, _, _, buyer, agent, url = purchase
    endpoint = f"{url}/purchase"
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    started = client.post(endpoint, headers={**agent, "Idempotency-Key": "before-revoke"})
    assert started.status_code == 200, started.text
    payment = started.json()
    revoke = f"{PREFIX}/grants/{grant_id_for_quote(url)}/revoke"
    assert client.post(revoke, headers=buyer).status_code == 204

    webhook = client.post(
        "/api/v1/payments/webhook/dev", headers=headers(shop, "integration-key"),
        json={"payment_id": payment["payment_id"], "status": "succeeded"},
    )
    assert webhook.status_code == 200, webhook.text
    paid = {**payment, "payment_status": "succeeded", "next_action": None}
    for _ in range(2):
        assert client.get(endpoint, headers=buyer).json() == paid
    assert client.get(endpoint, headers=agent).status_code == 401
    assert client.post(endpoint, headers={**agent, "Idempotency-Key": "after-revoke"}).status_code == 401


def test_revocation_between_order_commit_and_payment_dispatch(purchase, monkeypatch):
    client, shop, _, _, buyer, agent, url = purchase
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    grant_id = grant_id_for_quote(url)

    @contextmanager
    def revoke_after_reservation():
        with session_scope() as session:
            yield session
        with session_scope() as session:
            assert AgentCheckoutRepository(session, shop).revoke_grant(grant_id, 123) == grant_id

    def unexpected_dispatch(*args, **kwargs):
        pytest.fail("Payment dispatched after revocation")

    with monkeypatch.context() as patch:
        patch.setattr(agent_checkout, "session_scope", revoke_after_reservation)
        patch.setattr(DevPaymentConnector, "create_intent", unexpected_dispatch)
        response = client.post(f"{url}/purchase", headers={**agent, "Idempotency-Key": "race"})
    assert response.status_code == 401
    recorded = client.get(f"{url}/purchase", headers=buyer)
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["payment_status"] == "pending"
    assert recorded.json()["next_action"] is None
