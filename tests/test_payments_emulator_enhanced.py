import uuid
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_payment_emulator_create():
    """Тест создания платежа через эмулятор"""
    # Создаём тестовый заказ
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        
        # Подготавливаем данные
        s.execute(
            pg_insert(t_products)
            .values(id="pay-product", external_id="pay-product", title="Payment Product")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="pay-offer", product_id="pay-product", sku="pay-offer")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
        s.execute(
            pg_insert(t_prices)
            .values(offer_id="pay-offer", price_type="regular", amount=150.0, currency="RUB")
            .on_conflict_do_nothing(index_elements=[t_prices.c.offer_id, t_prices.c.price_type])
        )
        s.execute(
            pg_insert(t_stocks)
            .values(warehouse_id="main", offer_id="pay-offer", qty=10.0)
            .on_conflict_do_nothing(index_elements=[t_stocks.c.warehouse_id, t_stocks.c.offer_id])
        )
        
        # Создаём заказ
        order_id = f"pay-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=150.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_order_items)
            .values(order_id=order_id, offer_id="pay-offer", qty=1.0, price=150.0)
            .on_conflict_do_nothing()
        )
        s.commit()
    
    # Создаём платёж
    response = client.post(
        "/internal/payments_emulator/create",
        json={
            "order_id": order_id,
            "amount": 150.0,
            "payment_method": "card",
            "description": "Test payment"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "payment_id" in data
    assert data["status"] == "pending"
    assert data["amount"] == 150.0
    assert data["order_id"] == order_id
    assert "payment_url" in data
    assert "created_at" in data
    
    return data["payment_id"]


def test_payment_emulator_callback():
    """Тест callback платежа"""
    payment_id = test_payment_emulator_create()
    
    # Симулируем успешную оплату
    response = client.post(
        "/internal/payments_emulator/callback",
        json={
            "payment_id": payment_id,
            "status": "paid",
            "external_transaction_id": f"ext_{uuid.uuid4().hex[:8]}"
        }
    )
    
    assert response.status_code == 200
    assert response.json()["ok"] is True
    
    # Проверяем, что статус заказа изменился
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)
        
        payment_row = s.execute(t_payments.select().where(t_payments.c.id == payment_id)).mappings().first()
        order_row = s.execute(t_orders.select().where(t_orders.c.id == payment_row["order_id"])).mappings().first()
        
        assert payment_row["status"] == "paid"
        assert order_row["status"] == "paid"


def test_payment_emulator_status():
    """Тест получения статуса платежа"""
    payment_id = test_payment_emulator_create()
    
    # Получаем статус платежа
    response = client.get(f"/internal/payments_emulator/status/{payment_id}")
    
    assert response.status_code == 200
    data = response.json()
    assert data["payment_id"] == payment_id
    assert data["status"] == "pending"
    assert data["amount"] == 150.0
    assert "created_at" in data
    assert "updated_at" in data


def test_payment_emulator_simulate():
    """Тест симуляции изменения статуса платежа"""
    payment_id = test_payment_emulator_create()
    
    # Симулируем изменение статуса на failed
    response = client.post(f"/internal/payments_emulator/simulate/{payment_id}?status=failed")
    
    assert response.status_code == 200
    assert response.json()["ok"] is True
    
    # Проверяем статус
    response = client.get(f"/internal/payments_emulator/status/{payment_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "failed"
    assert data["failure_reason"] == "Simulated failure"


def test_payment_emulator_idempotency():
    """Тест идемпотентности создания платежа"""
    # Создаём тестовый заказ
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        
        order_id = f"idem-pay-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="new", channel="web", total=200.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()
    
    idempotency_key = f"idem-pay-key-{uuid.uuid4().hex[:16]}"
    payment_data = {
        "order_id": order_id,
        "amount": 200.0,
        "payment_method": "card"
    }
    
    # Первый запрос
    response1 = client.post(
        "/internal/payments_emulator/create",
        json=payment_data,
        headers={"X-Idempotency-Key": idempotency_key}
    )
    
    assert response1.status_code == 200
    data1 = response1.json()
    
    # Второй запрос с тем же ключом
    response2 = client.post(
        "/internal/payments_emulator/create",
        json=payment_data,
        headers={"X-Idempotency-Key": idempotency_key}
    )
    
    assert response2.status_code == 200
    data2 = response2.json()
    
    # Ответы должны быть идентичными
    assert data1 == data2


def test_payment_emulator_errors():
    """Тест обработки ошибок в эмуляторе"""
    # Тест с несуществующим заказом
    response = client.post(
        "/internal/payments_emulator/create",
        json={
            "order_id": "non-existent-order",
            "amount": 100.0
        }
    )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "order_not_found"
    
    # Тест с уже оплаченным заказом
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        
        order_id = f"paid-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(id=order_id, status="paid", channel="web", total=100.0)
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()
    
    response = client.post(
        "/internal/payments_emulator/create",
        json={
            "order_id": order_id,
            "amount": 100.0
        }
    )
    
    assert response.status_code == 409
    data = response.json()
    assert data["detail"]["code"] == "order_already_paid"


def test_payment_emulator_callback_errors():
    """Тест ошибок в callback"""
    # Тест с несуществующим платежом
    response = client.post(
        "/internal/payments_emulator/callback",
        json={
            "payment_id": "non-existent-payment",
            "status": "paid"
        }
    )
    
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "payment_not_found"
    
    # Тест с невалидным статусом
    payment_id = test_payment_emulator_create()
    
    response = client.post(
        "/internal/payments_emulator/callback",
        json={
            "payment_id": payment_id,
            "status": "invalid_status"
        }
    )
    
    assert response.status_code == 422
