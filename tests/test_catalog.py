from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_catalog_products():
    r = client.get("/api/v1/catalog/products")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert len(r.json()) >= 2


def test_catalog_offers_filter():
    r = client.get("/api/v1/catalog/offers", params={"product_id": "p-100"})
    assert r.status_code == 200
    items = r.json()
    assert all(o["product_id"] == "p-100" for o in items)


