from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_stocks_batch_success(publish_batch_catalog):
    _, (first, second) = publish_batch_catalog(client, 2, with_offers=True)
    payload = [
        {"warehouse_id": "w1", "offer_id": first, "qty": 10},
        {"warehouse_id": "w1", "offer_id": second, "qty": 0},
    ]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_stocks_batch_partial_errors(publish_batch_catalog):
    _, (first, second, third) = publish_batch_catalog(client, 3, with_offers=True)
    payload = [
        {"warehouse_id": "w1", "offer_id": first, "qty": 10},
        {"warehouse_id": "w1", "offer_id": second},  # qty missing
        {"offer_id": third, "qty": 5},  # warehouse_id missing
    ]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_stocks_idempotency(publish_batch_catalog):
    _, (offer_id,) = publish_batch_catalog(client, 1, with_offers=True)
    payload = [{"warehouse_id": "w1", "offer_id": offer_id, "qty": 10}]
    headers = {"Idempotency-Key": offer_id}
    r1 = client.post("/api/v1/stocks:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/stocks:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_stocks_idempotency_conflict(publish_batch_catalog):
    _, (offer_id,) = publish_batch_catalog(client, 1, with_offers=True)
    headers = {"Idempotency-Key": offer_id}
    r1 = client.post("/api/v1/stocks:batch", json=[{"warehouse_id": "w1", "offer_id": offer_id, "qty": 10}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/stocks:batch", json=[{"warehouse_id": "w1", "offer_id": offer_id, "qty": 11}], headers=headers)
    assert r2.status_code == 409


