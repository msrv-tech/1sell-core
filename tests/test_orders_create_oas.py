import uuid
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_orders_conflict_error_shape():
    # подготовим валидный SKU
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_products)
            .values(id="pseed_oas", external_id="pseed_oas", title="Seed")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="sku_oas", product_id="pseed_oas", sku="sku_oas")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
    order_id = f"o-{uuid.uuid4().hex[:6]}"
    payload = {
        "id": order_id,
        "status": "new",
        "items": [{"offer_id": "sku_oas", "qty": 1}],
    }
    r1 = client.post("/api/v1/orders", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/orders", json=payload)
    assert r2.status_code == 409
    body = r2.json()
    assert "error" in body
    assert body["error"]["code"] == "http_error"
    assert body["error"]["message"]


