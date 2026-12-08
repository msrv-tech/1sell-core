import hmac
from hashlib import sha256
import json
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core import admin
from src.core.api import webhooks
from src.core.app import create_app
from src.core.db import session_scope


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


def test_signed_webhook_replays_only_same_body(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "test-webhook-secret")
    marker = uuid4().hex
    path = "/internal/webhooks/test.event"

    def send(status):
        body = json.dumps({"reference": marker, "status": status}).encode()
        return client.post(path, content=body, headers={
            "Idempotency-Key": marker,
            "X-Signature": sign(body, "test-webhook-secret"),
        })

    assert send("new").json() == send("new").json() == {"ok": True}
    assert send("shipped").status_code == 409
    with session_scope(tenant_id="default") as session:
        count = session.scalar(text("""
            SELECT count(*) FROM incoming_events
            WHERE tenant_id = 'default' AND event_type = 'test.event' AND payload->>'reference' = :ref
        """), {"ref": marker})
    assert count == 1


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


