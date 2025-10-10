import hmac
from hashlib import sha256
import json

from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), msg=body, digestmod=sha256).hexdigest()


def test_channel_specific_secret(monkeypatch):
    # Настраиваем секреты по каналам
    monkeypatch.setenv("WEBHOOK_SECRETS", "orders.status_changed:s1,prices.updated:s2")
    payload = {"id": 1}
    body = json.dumps(payload).encode("utf-8")

    # верная подпись для канала orders.status_changed
    r_ok = client.post("/internal/webhooks/orders.status_changed", data=body, headers={"X-Signature": sign(body, "s1")})
    assert r_ok.status_code == 200

    # неверная подпись для канала prices.updated
    r_bad = client.post("/internal/webhooks/prices.updated", data=body, headers={"X-Signature": sign(body, "s1")})
    assert r_bad.status_code == 401


