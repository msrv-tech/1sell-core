import os

from fastapi.testclient import TestClient

from src.core.api.products_batch import app


client = TestClient(app)


def test_ratelimit_429(monkeypatch):
    # жёсткие лимиты для теста
    monkeypatch.setenv("RATE_LIMIT_RPS", "1")
    monkeypatch.setenv("RATE_LIMIT_BURST", "1")
    # write запросы идут под авторизацией отключённой (нет API_KEYS) — ОК
    payload = [{"external_id": "p", "title": "P"}]
    r1 = client.post("/api/v1/products:batch", json=payload)
    r2 = client.post("/api/v1/products:batch", json=payload)
    assert r1.status_code in (200, 409)
    assert r2.status_code == 429


