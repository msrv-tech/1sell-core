import os

from fastapi.testclient import TestClient

from src.core.api.products_batch import app


client = TestClient(app)


def test_auth_missing_bearer(monkeypatch):
    monkeypatch.setenv("API_KEYS", "k:write")
    r = client.post("/api/v1/products:batch", json=[{"external_id": "p1", "title": "P"}])
    assert r.status_code == 401


def test_auth_forbidden_write(monkeypatch):
    monkeypatch.setenv("API_KEYS", "k1:read")
    r = client.post("/api/v1/products:batch", json=[{"external_id": "p1", "title": "P"}], headers={"Authorization": "Bearer k1"})
    assert r.status_code == 403


def test_auth_ok_write(monkeypatch):
    monkeypatch.setenv("API_KEYS", "k2:write")
    r = client.post("/api/v1/products:batch", json=[{"external_id": "p1", "title": "P"}], headers={"Authorization": "Bearer k2"})
    # пропустит в мидлварь; валидатор/обработчик может вернуть 200/409 — главное, не 401/403
    assert r.status_code in (200, 409)


