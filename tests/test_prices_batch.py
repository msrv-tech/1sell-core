from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_prices_batch_success(publish_batch_catalog):
    _, (offer_id,) = publish_batch_catalog(client, 1, with_offers=True)
    payload = [
        {"offer_id": offer_id, "price_type": "base", "amount": 100.0},
        {"offer_id": offer_id, "price_type": "promo", "amount": 90.0},
    ]
    r = client.post("/api/v1/prices:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_prices_batch_partial_errors(publish_batch_catalog):
    _, (first, second) = publish_batch_catalog(client, 2, with_offers=True)
    payload = [
        {"offer_id": first, "price_type": "base", "amount": 100.0},
        {"offer_id": second, "price_type": "bad"},  # amount missing
        {"price_type": "x", "amount": 1.0},  # offer_id missing
    ]
    r = client.post("/api/v1/prices:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_prices_idempotency(publish_batch_catalog):
    _, (offer_id,) = publish_batch_catalog(client, 1, with_offers=True)
    payload = [{"offer_id": offer_id, "price_type": "base", "amount": 100.0}]
    headers = {"Idempotency-Key": offer_id}
    r1 = client.post("/api/v1/prices:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/prices:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_prices_idempotency_conflict(publish_batch_catalog):
    _, (offer_id,) = publish_batch_catalog(client, 1, with_offers=True)
    headers = {"Idempotency-Key": offer_id}
    r1 = client.post("/api/v1/prices:batch", json=[{"offer_id": offer_id, "price_type": "base", "amount": 100}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/prices:batch", json=[{"offer_id": offer_id, "price_type": "base", "amount": 101}], headers=headers)
    assert r2.status_code == 409


