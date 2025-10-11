import uuid
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_emulator_create_and_paid_updates_order():
    # seed offer/product and create order
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_products)
            .values(id="pseed_pay", external_id="pseed_pay", title="SeedPay")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="sku_pay", product_id="pseed_pay", sku="sku_pay")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )

    order_id = f"o-{uuid.uuid4().hex[:6]}"
    r_order = client.post(
        "/api/v1/orders", json={"id": order_id, "status": "new", "items": [{"offer_id": "sku_pay", "qty": 1}]}
    )
    assert r_order.status_code == 201

    r_create = client.post("/internal/payments_emulator/create", json={"order_id": order_id, "amount": 10.0})
    assert r_create.status_code == 200
    pid = r_create.json()["payment_id"]

    r_cb = client.post("/internal/payments_emulator/callback", json={"payment_id": pid, "status": "paid"})
    assert r_cb.status_code == 200

    # проверим статус заказа
    with session_scope() as s:
        t_orders = Table("orders", MetaData(), autoload_with=s.bind)
        row = s.execute(t_orders.select().where(t_orders.c.id == order_id)).mappings().first()
        assert row["status"] == "paid"


