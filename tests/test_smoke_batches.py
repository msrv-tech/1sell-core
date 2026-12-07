from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_smoke_products_batch_small():
    payload = [{"external_id": f"p{i}", "title": f"Prod {i}"} for i in range(10)]
    r = client.post("/api/v1/products:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 10


def test_smoke_offers_batch_small(publish_batch_catalog):
    product_ids, _ = publish_batch_catalog(client, 10)
    payload = [{"product_id": product_id, "sku": f"sku{i}"} for i, product_id in enumerate(product_ids)]
    r = client.post("/api/v1/offers:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


def test_smoke_prices_batch_small(publish_batch_catalog):
    _, offer_ids = publish_batch_catalog(client, 10, with_offers=True)
    payload = [
        {"offer_id": offer_id, "price_type": "base", "amount": float(100 + i)}
        for i, offer_id in enumerate(offer_ids)
    ]
    r = client.post("/api/v1/prices:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


def test_smoke_stocks_batch_small(publish_batch_catalog):
    _, offer_ids = publish_batch_catalog(client, 10, with_offers=True)
    payload = [{"warehouse_id": "w1", "offer_id": offer_id, "qty": i} for i, offer_id in enumerate(offer_ids)]
    r = client.post("/api/v1/stocks:batch", json=payload)
    assert r.status_code == 200
    assert r.json()["succeeded"] == 10


