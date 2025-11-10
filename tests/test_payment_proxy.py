import uuid

from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def _prepare_order(order_id: str, total: float = 120.0) -> None:
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=total)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()


def test_create_intent_and_idempotency():
    order_id = f"pp-order-{uuid.uuid4().hex[:8]}"
    _prepare_order(order_id, 120.0)

    payload = {"order_id": order_id, "amount": 120.0, "currency": "RUB"}
    idem_key = f"idemp-{uuid.uuid4().hex}"

    r1 = client.post(
        "/api/v1/payments/intents",
        json=payload,
        headers={"Idempotency-Key": idem_key},
    )
    assert r1.status_code == 201
    data1 = r1.json()
    assert data1["order_id"] == order_id
    assert data1["status"] in {"created", "pending", "requires_action"}
    assert data1["currency"] == "RUB"

    r2 = client.post(
        "/api/v1/payments/intents",
        json=payload,
        headers={"Idempotency-Key": idem_key},
    )
    assert r2.status_code == 201
    assert r2.json() == data1

    # Ensure GET returns the same intent
    r_get = client.get(f"/api/v1/payments/intents/{data1['id']}")
    assert r_get.status_code == 200
    assert r_get.json()["id"] == data1["id"]


def test_cancel_intent_and_webhook_updates():
    order_id = f"pp-cancel-{uuid.uuid4().hex[:8]}"
    _prepare_order(order_id, 75.0)

    create_resp = client.post(
        "/api/v1/payments/intents",
        json={"order_id": order_id, "amount": 75.0, "currency": "RUB"},
    )
    assert create_resp.status_code == 201
    payment_id = create_resp.json()["id"]

    cancel_resp = client.post(
        f"/api/v1/payments/intents/{payment_id}",
        headers={"Idempotency-Key": f"cancel-{uuid.uuid4().hex}"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Simulate webhook to set succeeded status
    webhook_resp = client.post(
        "/api/v1/payments/webhook/dev",
        json={
            "payment_id": payment_id,
            "provider_intent_id": cancel_resp.json().get("provider_intent_id"),
            "status": "succeeded",
        },
    )
    assert webhook_resp.status_code == 200
    assert webhook_resp.json()["status"] == "succeeded"

    # Verify order status updated
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        order_row = (
            s.execute(t_orders.select().where(t_orders.c.id == order_id))
            .mappings()
            .first()
        )
        assert order_row["status"] == "paid"


def test_create_refund_marks_payment_refunded():
    order_id = f"pp-refund-{uuid.uuid4().hex[:8]}"
    _prepare_order(order_id, 55.0)

    create_resp = client.post(
        "/api/v1/payments/intents",
        json={"order_id": order_id, "amount": 55.0, "currency": "RUB"},
    )
    assert create_resp.status_code == 201
    payment_id = create_resp.json()["id"]

    # Mark payment as succeeded via webhook to allow refund
    client.post(
        "/api/v1/payments/webhook/dev",
        json={
            "payment_id": payment_id,
            "provider_intent_id": create_resp.json().get("provider_intent_id"),
            "status": "succeeded",
        },
    )

    refund_resp = client.post(
        "/api/v1/payments/refunds",
        json={"payment_id": payment_id, "amount": 55.0},
        headers={"Idempotency-Key": f"refund-{uuid.uuid4().hex}"},
    )
    assert refund_resp.status_code == 201
    refund_data = refund_resp.json()
    assert refund_data["status"] == "succeeded"
    assert refund_data["payment_id"] == payment_id

    # GET refund
    refund_get = client.get(f"/api/v1/payments/refunds/{refund_data['id']}")
    assert refund_get.status_code == 200
    assert refund_get.json()["id"] == refund_data["id"]

    # Payment should be refunded and order status updated
    payment_get = client.get(f"/api/v1/payments/intents/{payment_id}")
    assert payment_get.status_code == 200
    assert payment_get.json()["status"] == "refunded"

    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        order_row = (
            s.execute(t_orders.select().where(t_orders.c.id == order_id))
            .mappings()
            .first()
        )
        assert order_row["status"] == "refunded"

