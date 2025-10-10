import os
import uuid

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"
client = TestClient(create_app())


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_create_order():
    # seed offer
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_products)
            .values(id="pseed1", external_id="pseed1", title="Seed1")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="sku1", product_id="pseed1", sku="sku1")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )

    order_id = f"o-dev-{uuid.uuid4().hex[:8]}"
    payload = {
        "id": order_id,
        "status": "new",
        "channel": "web",
        "total": 100.0,
        "items": [{"offer_id": "sku1", "qty": 1, "price": 100.0}],
    }
    r = client.post("/api/v1/orders", json=payload)
    assert r.status_code == 201
    assert r.json()["id"] == payload["id"]


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_create_order_conflict():
    # seed offer
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_products)
            .values(id="pseed2", external_id="pseed2", title="Seed2")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        # используем другой SKU, чтобы не конфликтовать с предыдущим тестом
        s.execute(
            pg_insert(t_offers)
            .values(id="sku2", product_id="pseed2", sku="sku2")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
    order_id = f"o-dev-{uuid.uuid4().hex[:8]}"
    payload = {
        "id": order_id,
        "status": "new",
        "items": [{"offer_id": "sku2", "qty": 1}],
    }
    r1 = client.post("/api/v1/orders", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/orders", json=payload)
    assert r2.status_code == 409


