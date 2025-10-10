from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_per_tenant_limits(monkeypatch):
    # A имеет низкий лимит, B — высокий
    monkeypatch.setenv("TENANT_LIMITS", '{"A": {"rps": 0, "burst": 1}, "B": {"rps": 100, "burst": 100}}')
    payload = [{"external_id": "p", "title": "P"}]

    statuses = [client.post("/api/v1/products:batch", json=payload, headers={"X-Tenant-Id": "A"}).status_code for _ in range(4)]
    assert any(s == 429 for s in statuses)

    # другой тенант не должен быть ограничен этим же ключом
    r_ok = client.post("/api/v1/products:batch", json=payload, headers={"X-Tenant-Id": "B"})
    assert r_ok.status_code in (200, 409)


