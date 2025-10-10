from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_stocks_batch_success():
    payload = [
        {"warehouse_id": "w1", "offer_id": "o1", "qty": 10},
        {"warehouse_id": "w1", "offer_id": "o2", "qty": 0},
    ]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_stocks_batch_partial_errors():
    payload = [
        {"warehouse_id": "w1", "offer_id": "o1", "qty": 10},
        {"warehouse_id": "w1", "offer_id": "o2"},  # qty missing
        {"offer_id": "o3", "qty": 5},  # warehouse_id missing
    ]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_stocks_idempotency():
    payload = [{"warehouse_id": "w1", "offer_id": "o1", "qty": 10}]
    headers = {"Idempotency-Key": "k-stock-1"}
    r1 = client.post("/api/v1/stocks:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/stocks:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_stocks_idempotency_conflict():
    headers = {"Idempotency-Key": "k-stock-2"}
    r1 = client.post("/api/v1/stocks:batch", json=[{"warehouse_id": "w1", "offer_id": "o1", "qty": 10}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/stocks:batch", json=[{"warehouse_id": "w1", "offer_id": "o1", "qty": 11}], headers=headers)
    assert r2.status_code == 409


