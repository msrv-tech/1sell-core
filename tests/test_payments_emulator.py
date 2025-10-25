import uuid
from sqlalchemy import MetaData, Table
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_emulator_create_and_paid_updates_order():
    # используем существующий офер из демо данных
    order_id = f"o-{uuid.uuid4().hex[:6]}"
    r_order = client.post(
        "/api/v1/orders", json={"id": order_id, "status": "new", "items": [{"offer_id": "KT001-104", "qty": 1, "price": 899.0}]}
    )
    assert r_order.status_code == 201

    r_create = client.post("/internal/payments_emulator/create", json={"order_id": order_id, "amount": 899.0})
    assert r_create.status_code == 200
    pid = r_create.json()["payment_id"]

    r_cb = client.post("/internal/payments_emulator/callback", json={"payment_id": pid, "status": "paid"})
    assert r_cb.status_code == 200

    # проверим статус заказа
    with session_scope() as s:
        t_orders = Table("orders", MetaData(), autoload_with=s.bind)
        row = s.execute(t_orders.select().where(t_orders.c.id == order_id)).mappings().first()
        assert row["status"] == "paid"


