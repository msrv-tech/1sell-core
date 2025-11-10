from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert


client = TestClient(create_app())


def test_get_payment_status_public():
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)
        # очистим возможные остатки от предыдущих прогонов
        s.execute(t_payments.delete().where(t_payments.c.id == "pm-ps1"))
        s.execute(t_orders.delete().where(t_orders.c.id == "ord-ps1"))
        s.execute(insert(t_orders).values(id="ord-ps1", status="new"))
        s.execute(
            insert(t_payments).values(
                {
                    "id": "pm-ps1",
                    "order_id": "ord-ps1",
                    "status": "pending",
                    "amount": 123.45,
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
        )

    r = client.get("/api/v1/payments/pm-ps1/status")
    assert r.status_code == 200
    data = r.json()
    assert data["payment_id"] == "pm-ps1"
    assert data["status"] == "pending"
    assert data["order_id"] == "ord-ps1"

