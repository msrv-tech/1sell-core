from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_key_specific_limit_and_metrics(monkeypatch):
    # Жёсткий лимит по ключу
    monkeypatch.setenv("KEY_LIMITS", '{"k1": {"rps": 0, "burst": 1}}')
    payload = [{"external_id": "p", "title": "P"}]
    headers = {"Authorization": "Bearer k1", "X-Tenant-Id": "A"}

    statuses = [client.post("/api/v1/products:batch", json=payload, headers=headers).status_code for _ in range(3)]
    assert any(s == 429 for s in statuses)

    # метрики
    m = client.get("/metrics").text
    assert "rate_limit_rejections_total" in m


