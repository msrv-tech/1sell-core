from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_products_batch_success():
    payload = [
        {"external_id": "p1", "title": "Prod 1"},
        {"external_id": "p2", "title": "Prod 2"},
    ]
    r = client.post("/api/v1/products:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert data.get("errors") is None


def test_products_batch_partial_errors_and_validation():
    payload = [
        {"external_id": "ok1", "title": "OK"},
        {"external_id": "bad1"},  # no title
        {"title": "bad2"},  # no external_id
    ]
    r = client.post("/api/v1/products:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 2
    assert isinstance(data.get("errors"), list)
    # Индексы 1 и 2 должны быть в ошибках
    err_indices = sorted(e["index"] for e in data["errors"])
    assert err_indices == [1, 2]


def test_idempotency_same_body_returns_same_response():
    payload = [{"external_id": "i1", "title": "Item"}]
    headers = {"Idempotency-Key": "k-1"}
    r1 = client.post("/api/v1/products:batch", json=payload, headers=headers)
    r2 = client.post("/api/v1/products:batch", json=payload, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()


def test_idempotency_conflict_on_different_body():
    headers = {"Idempotency-Key": "k-2"}
    r1 = client.post("/api/v1/products:batch", json=[{"external_id": "x", "title": "A"}], headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/products:batch", json=[{"external_id": "x", "title": "B"}], headers=headers)
    assert r2.status_code == 409


