import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest
from sqlalchemy import text

from src.core.db import session_scope
from src.core.payments.connectors.yookassa import YooKassaTestConnector

from test_agent_checkout import checkout, headers
from test_agent_yookassa_purchase import buy, sandbox_checkout


PAYMENTS = "/api/v1/payments"


@pytest.fixture
def refund_checkout(sandbox_checkout, monkeypatch):
    client, buyer, agent, url, _, _, controls = sandbox_checkout
    assert client.post(f"{url}/confirm", headers=buyer).status_code == 200
    started = buy(client, url, agent)
    assert started.status_code == 200, started.text
    purchase = started.json()
    shop = buyer["X-Tenant-Id"]
    integration = headers(shop, "integration-key")
    payment_id = purchase["payment_id"]
    provider_payment = {
        "id": "provider-123", "test": True, "status": "succeeded",
        "amount": {"value": "39.98", "currency": "RUB"},
        "metadata": {"order_id": purchase["order_id"], "payment_id": payment_id},
    }
    controls = {
        "shop": {"account_id": "123", "test": True},
        "lose_response": False, "override": {}, "attempts": [], "calls": [],
        "payment": provider_payment, "refund_status": "succeeded",
    }
    refunds = {}

    def handle(request):
        assert request.headers["Authorization"] == "Basic MTIzOnRlc3Rfa2V5"
        path = request.url.path
        controls["calls"].append((request.method, path))
        if path == "/v3/me":
            return httpx.Response(200, json=controls["shop"])
        if path == "/v3/payments/provider-123":
            return httpx.Response(200, json=provider_payment)
        if path == "/v3/payments/provider-123/cancel":
            assert request.method == "POST"
            assert provider_payment["status"] == "waiting_for_capture"
            provider_payment["status"] = "canceled"
            return httpx.Response(200, json=provider_payment)
        if path.startswith("/v3/refunds/"):
            assert request.method == "GET"
            match = next(refund for refund in refunds.values() if refund["id"] == path.split("/")[-1])
            return httpx.Response(200, json={
                **match, "status": controls["refund_status"], **controls["override"],
            })
        assert request.method == "POST" and path == "/v3/refunds"
        key = request.headers["Idempotence-Key"]
        payload = json.loads(request.content)
        assert payload["payment_id"] == "provider-123"
        assert key != payment_id
        controls["attempts"].append((key, payload))
        refund = refunds.setdefault(key, {
            **payload, "id": f"provider-refund-{len(refunds)}", "status": controls["refund_status"],
        })
        if controls["lose_response"]:
            raise httpx.ReadTimeout("response lost", request=request)
        return httpx.Response(200, json={**refund, **controls["override"]})

    make_client = YooKassaTestConnector._client

    def mock_client(connector):
        connector._transport = httpx.MockTransport(handle)
        return make_client(connector)

    monkeypatch.setattr(YooKassaTestConnector, "_client", mock_client)
    return client, integration, buyer, agent, payment_id, controls


def cancel(client, integration, payment_id):
    return client.post(f"{PAYMENTS}/intents/{payment_id}", headers=integration)


def refund(client, auth, payment_id, amount, key="refund-1"):
    return client.post(
        f"{PAYMENTS}/refunds", headers={**auth, "Idempotency-Key": key},
        json={"payment_id": payment_id, "amount": amount},
    )


@pytest.mark.parametrize("amounts", [("39.98",), ("10.00", "29.98")])
def test_full_and_partial_test_refunds(refund_checkout, amounts):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    assert not any(path.endswith("/cancel") for _, path in controls["calls"])
    for index, amount in enumerate(amounts):
        result = refund(client, auth, payment_id, amount, key=f"part-{index}")
        assert result.status_code == 201, result.text
        assert result.json()["status"] == "succeeded"
        state = client.get(f"{PAYMENTS}/intents/{payment_id}", headers=auth).json()
        assert state["status"] == ("refunded" if index == len(amounts) - 1 else "succeeded")
        assert controls["attempts"][-1][1]["amount"] == {"value": amount, "currency": "RUB"}


def test_lost_refund_response_retains_reservation_and_key(refund_checkout):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    controls["lose_response"] = True
    assert refund(client, auth, payment_id, "25.00").status_code == 400
    assert refund(client, auth, payment_id, "25.00", key="another").status_code == 400
    assert refund(client, auth, payment_id, "24.99").status_code == 400
    controls["lose_response"] = False
    result = refund(client, auth, payment_id, "25.00")
    assert result.status_code == 201, result.text
    assert controls["attempts"] == [controls["attempts"][0]] * 2
    assert refund(client, auth, payment_id, "25.00").json() == result.json()
    assert len(controls["attempts"]) == 2


def test_concurrent_refunds_cannot_exceed_confirmed_amount(refund_checkout):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    start = Barrier(2)

    def try_refund(key):
        start.wait(timeout=5)
        return refund(client, auth, payment_id, "25.00", key=key).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(try_refund, ("first", "second")))
    assert sorted(statuses) == [201, 400]
    assert len(controls["attempts"]) == 1


def test_expired_unknown_refund_cannot_be_resent(refund_checkout):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    controls["lose_response"] = True
    assert refund(client, auth, payment_id, "39.98").status_code == 400
    with session_scope(tenant_id=auth["X-Tenant-Id"]) as session:
        session.execute(text("""
            UPDATE payment_refunds SET retry_deadline = now() - interval '1 minute'
            WHERE payment_id = :payment_id
        """), {"payment_id": payment_id})
    controls["lose_response"] = False
    result = refund(client, auth, payment_id, "39.98")
    assert result.status_code == 400
    assert "yookassa_retry_window_expired" in result.text
    assert len(controls["attempts"]) == 1


@pytest.mark.parametrize("amount", ["40.00", "1.001", "0.01", "39.50", "0"])
def test_invalid_amount_never_reaches_provider(refund_checkout, amount):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    assert refund(client, auth, payment_id, amount).status_code in {400, 422}
    assert not controls["attempts"]


def test_only_bound_test_shop_and_integration_token_can_refund(refund_checkout, monkeypatch):
    client, auth, buyer, agent, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    calls = len(controls["calls"])
    for token in (buyer, agent):
        assert refund(client, token, payment_id, "39.98").status_code == 401
    with monkeypatch.context() as config:
        config.delenv("API_KEYS")
        assert refund(client, buyer, payment_id, "39.98").status_code == 401
    foreign = {**auth, "X-Tenant-Id": "foreign-refund-shop"}
    assert refund(client, foreign, payment_id, "39.98").status_code == 404
    assert len(controls["calls"]) == calls

    for shop in ({"account_id": "123", "test": False}, {"account_id": "456", "test": True}):
        controls["shop"] = shop
        assert refund(client, auth, payment_id, "39.98").status_code == 400
        assert not controls["attempts"]
    controls["shop"] = {"account_id": "123", "test": True}
    controls["payment"]["test"] = False
    assert refund(client, auth, payment_id, "39.98").status_code == 400
    assert not controls["attempts"]
    controls["payment"]["test"] = True
    controls["override"] = {"test": False}
    assert refund(client, auth, payment_id, "39.98").status_code == 400
    controls["override"] = {}
    assert refund(client, auth, payment_id, "39.98").status_code == 201
    assert controls["attempts"][0] == controls["attempts"][1]


def test_pending_refund_requires_matching_provider_read(refund_checkout):
    client, auth, _, _, payment_id, controls = refund_checkout
    assert cancel(client, auth, payment_id).json()["status"] == "succeeded"
    controls["refund_status"] = "pending"
    result = refund(client, auth, payment_id, "39.98")
    assert result.status_code == 201, result.text
    assert result.json()["status"] == "pending"
    url = f"{PAYMENTS}/refunds/{result.json()['id']}"
    controls["refund_status"] = "succeeded"
    for mismatch in (
        {"test": False}, {"id": "foreign-refund"}, {"payment_id": "foreign-payment"},
        {"amount": {"value": "39.97", "currency": "RUB"}},
        {"amount": {"value": "39.98", "currency": "USD"}},
    ):
        controls["override"] = mismatch
        assert client.get(url, headers=auth).status_code == 400
    controls["override"] = {}
    assert client.get(url, headers=auth).json()["status"] == "succeeded"
    assert len(controls["attempts"]) == 1


def test_cancel_waiting_for_capture_only(refund_checkout):
    client, auth, _, _, payment_id, controls = refund_checkout
    controls["payment"].update(status="pending")
    assert cancel(client, auth, payment_id).json()["status"] == "pending"
    assert not any(path.endswith("/cancel") for _, path in controls["calls"])
    controls["payment"].update(status="waiting_for_capture")
    result = cancel(client, auth, payment_id)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "cancelled"
    assert ("POST", "/v3/payments/provider-123/cancel") in controls["calls"]
    assert refund(client, auth, payment_id, "39.98").status_code == 400
