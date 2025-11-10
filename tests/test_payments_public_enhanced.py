import uuid
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_payment_status_public():
    """Тест получения статуса платежа через публичный API"""
    # Создаём тестовый платёж
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        order_id = f"pub-order-{uuid.uuid4().hex[:8]}"
        payment_id = f"pub-payment-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=300.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id,
                    "order_id": order_id,
                    "status": "pending",
                    "amount": 300.0,
                    "payment_method": "card",
                    "description": "Public API test",
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
            .on_conflict_do_nothing(index_elements=[t_payments.c.id])
        )
        s.commit()

    # Получаем статус платежа
    response = client.get(f"/api/v1/payments/{payment_id}/status")

    assert response.status_code == 200
    data = response.json()
    assert data["payment_id"] == payment_id
    assert data["order_id"] == order_id
    assert data["status"] == "pending"
    assert data["amount"] == 300.0
    assert data["payment_method"] == "card"
    assert data["description"] == "Public API test"
    assert "created_at" in data
    assert "updated_at" in data
    assert data["payment_url"] == f"/payments/{payment_id}/pay"


def test_payment_status_not_found():
    """Тест получения статуса несуществующего платежа"""
    response = client.get("/api/v1/payments/non-existent-payment/status")

    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "payment_not_found"


def test_order_payment_info():
    """Тест получения информации о платеже заказа"""
    # Создаём тестовые данные
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        order_id = f"info-order-{uuid.uuid4().hex[:8]}"
        payment_id = f"info-payment-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=250.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id,
                    "order_id": order_id,
                    "status": "pending",
                    "amount": 250.0,
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
            .on_conflict_do_nothing(index_elements=[t_payments.c.id])
        )
        s.commit()

    # Получаем информацию о платеже заказа
    response = client.get(f"/api/v1/orders/{order_id}/payment")

    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == order_id
    assert data["payment_id"] == payment_id
    assert data["payment_status"] == "pending"
    assert data["payment_amount"] == 250.0
    assert data["payment_url"] == f"/payments/{payment_id}/pay"


def test_order_payment_info_no_payment():
    """Тест получения информации о заказе без платежа"""
    # Создаём заказ без платежа
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id = f"no-pay-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=100.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    # Получаем информацию о платеже заказа
    response = client.get(f"/api/v1/orders/{order_id}/payment")

    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == order_id
    assert data["payment_id"] is None
    assert data["payment_status"] is None
    assert data["payment_amount"] is None
    assert data["payment_url"] is None


def test_order_payment_info_not_found():
    """Тест получения информации о несуществующем заказе"""
    response = client.get("/api/v1/orders/non-existent-order/payment")

    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "order_not_found"


def test_list_payments():
    """Тест получения списка платежей"""
    # Создаём тестовые платежи
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        order_id = f"list-order-{uuid.uuid4().hex[:8]}"
        payment_id1 = f"list-payment-1-{uuid.uuid4().hex[:8]}"
        payment_id2 = f"list-payment-2-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=400.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id1,
                    "order_id": order_id,
                    "status": "pending",
                    "amount": 400.0,
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
            .on_conflict_do_nothing(index_elements=[t_payments.c.id])
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id2,
                    "order_id": order_id,
                    "status": "succeeded",
                    "amount": 400.0,
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
            .on_conflict_do_nothing(index_elements=[t_payments.c.id])
        )
        s.commit()

    # Получаем список платежей
    response = client.get("/api/v1/payments")

    assert response.status_code == 200
    data = response.json()
    assert "payments" in data
    assert "total" in data
    assert "limit" in data
    assert "offset" in data
    assert len(data["payments"]) >= 2

    # Проверяем фильтрацию по заказу
    response = client.get(f"/api/v1/payments?order_id={order_id}")

    assert response.status_code == 200
    data = response.json()
    assert len(data["payments"]) == 2
    for payment in data["payments"]:
        assert payment["order_id"] == order_id

    # Проверяем фильтрацию по статусу
    response = client.get("/api/v1/payments?status=pending")

    assert response.status_code == 200
    data = response.json()
    for payment in data["payments"]:
        assert payment["status"] == "pending"


def test_payment_status_paid_no_url():
    """Тест что для оплаченного платежа не возвращается payment_url"""
    # Создаём оплаченный платёж
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        order_id = f"paid-order-{uuid.uuid4().hex[:8]}"
        payment_id = f"paid-payment-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="paid", channel="web", total=500.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id,
                    "order_id": order_id,
                    "status": "succeeded",
                    "amount": 500.0,
                    "currency": "RUB",
                    "provider": "dev",
                    "metadata": {},
                    "provider_payload": {},
                    "next_action": None,
                }
            )
            .on_conflict_do_nothing(index_elements=[t_payments.c.id])
        )
        s.commit()

    # Получаем статус платежа
    response = client.get(f"/api/v1/payments/{payment_id}/status")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "succeeded"
    assert data["payment_url"] is None
