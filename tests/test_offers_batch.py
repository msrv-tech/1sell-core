from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_offers_batch_success():
    payload = [
        {"product_id": "p1", "sku": "s1"},
        {"product_id": "p2", "sku": "s2"},
    ]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_offers_batch_partial_errors():
    payload = [
        {"product_id": "p1", "sku": "ok"},
        {"product_id": "p2"},  # no sku
        {"sku": "no_product"},  # no product_id
    ]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_offers_idempotency_same_body():
    payload = [{"product_id": "p", "sku": "s"}]
    headers = {"Idempotency-Key": "k-off-1"}
    r1 = client.post("/api/v1/offers:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/offers:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_offers_idempotency_conflict():
    headers = {"Idempotency-Key": "k-off-2"}
    r1 = client.post("/api/v1/offers:batch", json=[{"product_id": "p", "sku": "a"}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/offers:batch", json=[{"product_id": "p", "sku": "b"}], headers=headers)
    assert r2.status_code == 409


