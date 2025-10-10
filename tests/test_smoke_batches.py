from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_smoke_products_batch_small():
    payload = [{"external_id": f"p{i}", "title": f"Prod {i}"} for i in range(10)]
    r = client.post("/api/v1/products:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 10


def test_smoke_offers_batch_small():
    payload = [{"product_id": f"p{i}", "sku": f"sku{i}"} for i in range(10)]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


def test_smoke_prices_batch_small():
    payload = [
        {"offer_id": f"sku{i}", "price_type": "base", "amount": float(100 + i)}
        for i in range(10)
    ]
    r = client.post("/api/v1/prices:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


def test_smoke_stocks_batch_small():
    payload = [{"warehouse_id": "w1", "offer_id": f"sku{i}", "qty": i} for i in range(10)]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


