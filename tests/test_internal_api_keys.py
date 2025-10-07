from fastapi.testclient import TestClient

from src.core.api.products_batch import app


client = TestClient(app)


def test_internal_create_list_disable():
    # unauthorized
    r = client.get("/internal/api-keys")
    assert r.status_code == 401

    headers = {"X-Internal-Token": "dev-internal"}
    r = client.post("/internal/api-keys", params={"role": "write"}, headers=headers)
    assert r.status_code == 200
    key = r.json()["key"]

    r = client.get("/internal/api-keys", headers=headers)
    assert r.status_code == 200
    assert any(k["key"] == key for k in r.json())

    r = client.patch(f"/internal/api-keys/{key}/disable", headers=headers)
    assert r.status_code == 200

