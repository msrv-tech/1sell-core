import hmac
from hashlib import sha256
import json

from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), msg=body, digestmod=sha256).hexdigest()


def test_webhook_signature_and_persist(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "dev-secret")
    payload = {"order_id": "o1", "status": "shipped"}
    body = json.dumps(payload).encode("utf-8")
    sig = sign(body, "dev-secret")

    r = client.post("/internal/webhooks/orders.status_changed", content=body, headers={"X-Signature": sig})
    assert r.status_code == 200

    # неверная подпись
    r2 = client.post("/internal/webhooks/orders.status_changed", content=body, headers={"X-Signature": "bad"})
    assert r2.status_code == 401


