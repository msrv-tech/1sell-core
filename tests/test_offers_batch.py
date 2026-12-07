from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_offers_batch_success(publish_batch_catalog):
    (first, second), _ = publish_batch_catalog(client, 2)
    payload = [
        {"product_id": first, "sku": "s1"},
        {"product_id": second, "sku": "s2"},
    ]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_offers_batch_partial_errors(publish_batch_catalog):
    (first, second), _ = publish_batch_catalog(client, 2)
    payload = [
        {"product_id": first, "sku": "ok"},
        {"product_id": second},  # no sku
        {"sku": "no_product"},  # no product_id
    ]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_offers_idempotency_same_body(publish_batch_catalog):
    (product_id,), _ = publish_batch_catalog(client, 1)
    payload = [{"product_id": product_id, "sku": "s"}]
    headers = {"Idempotency-Key": product_id}
    r1 = client.post("/api/v1/offers:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/offers:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_offers_idempotency_conflict(publish_batch_catalog):
    (product_id,), _ = publish_batch_catalog(client, 1)
    headers = {"Idempotency-Key": product_id}
    r1 = client.post("/api/v1/offers:batch", json=[{"product_id": product_id, "sku": "a"}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/offers:batch", json=[{"product_id": product_id, "sku": "b"}], headers=headers)
    assert r2.status_code == 409


