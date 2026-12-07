import hmac
from hashlib import sha256
import json
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from src.core import admin
from src.core.api import webhooks
from src.core.app import create_app


client = TestClient(create_app())


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), msg=body, digestmod=sha256).hexdigest()


def test_webhook_signature_and_persist(monkeypatch):
    secret = "test-common-webhook-secret"
    monkeypatch.delenv("WEBHOOK_SECRETS", raising=False)
    monkeypatch.setenv("WEBHOOK_SECRET", secret)
    payload = {"order_id": "o1", "status": "shipped"}
    body = json.dumps(payload).encode("utf-8")
    sig = sign(body, secret)

    r = client.post("/internal/webhooks/orders.status_changed", content=body, headers={"X-Signature": sig})
    assert r.status_code == 200

    # неверная подпись
    r2 = client.post("/internal/webhooks/orders.status_changed", content=body, headers={"X-Signature": "bad"})
    assert r2.status_code == 401


@pytest.mark.asyncio
async def test_webhook_rejects_unconfigured_secret(monkeypatch):
    monkeypatch.delenv("WEBHOOK_SECRETS", raising=False)
    monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    session_scope = Mock(side_effect=AssertionError("unexpected database access"))
    monkeypatch.setattr(webhooks, "session_scope", session_scope)
    body = b'{"id": 1}'
    signature = sign(body, "dev-secret")

    async def receive():
        return {"type": "http.request", "body": body}

    request = Request({"type": "http"}, receive)
    with pytest.raises(HTTPException) as rejection:
        await webhooks.orders_status_changed(request, signature)
    assert rejection.value.status_code == 401
    with pytest.raises(HTTPException) as rejection:
        await webhooks.webhooks_channel("prices.updated", request, signature)
    assert rejection.value.status_code == 401
    session_scope.assert_not_called()

    assert "<code></code>" in admin.admin_webhooks("orders.status_changed", body.decode())


