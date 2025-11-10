import uuid
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_full_guest_order_flow():
    """Интеграционный тест полного flow гостевого заказа"""
    
    # 1. Подготавливаем тестовые данные (продукты, офферы, цены, остатки)
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        
        s.execute(
            pg_insert(t_products)
            .values(id="flow-product", external_id="flow-product", title="Flow Test Product")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="flow-offer", product_id="flow-product", sku="flow-offer")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
        s.execute(
            pg_insert(t_prices)
            .values(offer_id="flow-offer", price_type="regular", amount=500.0, currency="RUB")
            .on_conflict_do_nothing(index_elements=[t_prices.c.offer_id, t_prices.c.price_type])
        )
        s.execute(
            pg_insert(t_stocks)
            .values(warehouse_id="main", offer_id="flow-offer", qty=10.0)
            .on_conflict_do_nothing(index_elements=[t_stocks.c.warehouse_id, t_stocks.c.offer_id])
        )
        s.commit()
    
    # 2. Создаём гостевой заказ
    order_id = f"flow-order-{uuid.uuid4().hex[:8]}"
    
    order_response = client.post(
        "/api/v1/orders",
        json={
            "id": order_id,
            "status": "new",
            "channel": "web",
            "guest_email": "flow@example.com",
            "guest_phone": "+1234567890",
            "items": [
                {
                    "offer_id": "flow-offer",
                    "qty": 2.0
                }
            ]
        }
    )
    
    assert order_response.status_code == 201
    order_data = order_response.json()
    assert order_data["id"] == order_id
    assert order_data["total"] == 1000.0  # 2 * 500.0
    assert order_data["guest_email"] == "flow@example.com"
    assert order_data["guest_phone"] == "+1234567890"
    
    # 3. Создаём платёжный intent через прокси
    payment_response = client.post(
        "/api/v1/payments/intents",
        json={"order_id": order_id, "amount": 1000.0, "currency": "RUB"},
        headers={"Idempotency-Key": f"intent-{uuid.uuid4().hex}"},
    )
    
    assert payment_response.status_code == 201
    payment_data = payment_response.json()
    payment_id = payment_data["id"]
    provider_intent_id = payment_data.get("provider_intent_id")
    assert payment_data["status"] in {"pending", "requires_action"}
    assert payment_data["amount"] == 1000.0
    
    # 4. Проверяем информацию о платеже через публичный API
    payment_status_response = client.get(f"/api/v1/payments/{payment_id}/status")
    
    assert payment_status_response.status_code == 200
    payment_status_data = payment_status_response.json()
    assert payment_status_data["status"] in {"pending", "requires_action"}
    assert payment_status_data["payment_url"] == f"/payments/{payment_id}/pay"
    
    # 5. Проверяем информацию о платеже заказа
    order_payment_response = client.get(f"/api/v1/orders/{order_id}/payment")
    
    assert order_payment_response.status_code == 200
    order_payment_data = order_payment_response.json()
    assert order_payment_data["payment_id"] == payment_id
    assert order_payment_data["payment_status"] in {"pending", "requires_action"}
    assert order_payment_data["payment_url"] == f"/payments/{payment_id}/pay"
    
    # 6. Симулируем успешную оплату
    callback_response = client.post(
        "/api/v1/payments/webhook/dev",
        json={
            "payment_id": payment_id,
            "provider_intent_id": provider_intent_id,
            "status": "succeeded",
            "event_type": "payment.updated",
            "event_id": f"evt_{uuid.uuid4().hex[:8]}",
        },
    )
    
    assert callback_response.status_code == 200
    
    # 7. Проверяем, что статус заказа изменился на "paid"
    updated_payment_status = client.get(f"/api/v1/payments/{payment_id}/status")
    assert updated_payment_status.status_code == 200
    updated_data = updated_payment_status.json()
    assert updated_data["status"] == "succeeded"
    assert updated_data["payment_url"] is None  # Для оплаченного платежа URL не нужен
    
    # 8. Создаём magic-link для гостевого заказа
    magic_link_response = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link",
        json={
            "order_id": order_id,
            "email": "flow@example.com",
            "phone": "+1234567890"
        }
    )
    
    assert magic_link_response.status_code == 200
    magic_link_data = magic_link_response.json()
    access_token = magic_link_data["access_token"]
    assert "magic_link" in magic_link_data
    assert order_id in magic_link_data["magic_link"]
    
    # 9. Получаем информацию о заказе через magic-link
    guest_order_response = client.get(f"/api/v1/guest-orders/{order_id}?token={access_token}")
    
    assert guest_order_response.status_code == 200
    guest_order_data = guest_order_response.json()
    assert guest_order_data["order_id"] == order_id
    assert guest_order_data["status"] == "paid"  # Заказ должен быть оплачен
    assert guest_order_data["total"] == 1000.0
    assert guest_order_data["payment_status"] == "succeeded"
    assert guest_order_data["payment_url"] is None  # Платеж уже оплачен
    assert len(guest_order_data["items"]) == 1
    assert guest_order_data["items"][0]["offer_id"] == "flow-offer"
    assert guest_order_data["items"][0]["qty"] == 2.0
    assert guest_order_data["items"][0]["price"] == 500.0
    
    # 10. Проверяем токен доступа
    verify_response = client.post(
        f"/api/v1/guest-orders/{order_id}/verify-access",
        json={"access_token": access_token}
    )
    
    assert verify_response.status_code == 200
    verify_data = verify_response.json()
    assert verify_data["status"] == "verified"
    assert verify_data["order_id"] == order_id


def test_guest_order_flow_with_failed_payment():
    """Тест flow гостевого заказа с неудачной оплатой"""
    
    # Подготавливаем данные
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        
        s.execute(
            pg_insert(t_products)
            .values(id="failed-product", external_id="failed-product", title="Failed Payment Product")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="failed-offer", product_id="failed-product", sku="failed-offer")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
        s.execute(
            pg_insert(t_prices)
            .values(offer_id="failed-offer", price_type="regular", amount=300.0, currency="RUB")
            .on_conflict_do_nothing(index_elements=[t_prices.c.offer_id, t_prices.c.price_type])
        )
        s.execute(
            pg_insert(t_stocks)
            .values(warehouse_id="main", offer_id="failed-offer", qty=5.0)
            .on_conflict_do_nothing(index_elements=[t_stocks.c.warehouse_id, t_stocks.c.offer_id])
        )
        s.commit()
    
    # Создаём заказ
    order_id = f"failed-order-{uuid.uuid4().hex[:8]}"
    
    order_response = client.post(
        "/api/v1/orders",
        json={
            "id": order_id,
            "status": "new",
            "channel": "web",
            "guest_email": "failed@example.com",
            "items": [
                {
                    "offer_id": "failed-offer",
                    "qty": 1.0
                }
            ]
        }
    )
    
    assert order_response.status_code == 201
    
    # Создаём платёжный intent
    payment_response = client.post(
        "/api/v1/payments/intents",
        json={"order_id": order_id, "amount": 300.0, "currency": "RUB"},
        headers={"Idempotency-Key": f"intent-{uuid.uuid4().hex}"},
    )
    
    assert payment_response.status_code == 201
    payment_payload = payment_response.json()
    payment_id = payment_payload["id"]
    provider_intent_id = payment_payload.get("provider_intent_id")
    
    # Симулируем неудачную оплату через вебхук
    callback_response = client.post(
        "/api/v1/payments/webhook/dev",
        json={
            "payment_id": payment_id,
            "provider_intent_id": provider_intent_id,
            "status": "failed",
            "failure_reason": "Insufficient funds",
            "event_type": "payment.updated",
            "event_id": f"evt_{uuid.uuid4().hex[:8]}",
        },
    )
    
    assert callback_response.status_code == 200
    
    # Создаём magic-link
    magic_link_response = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link",
        json={
            "order_id": order_id,
            "email": "failed@example.com"
        }
    )
    
    assert magic_link_response.status_code == 200
    access_token = magic_link_response.json()["access_token"]
    
    # Проверяем информацию о заказе
    guest_order_response = client.get(f"/api/v1/guest-orders/{order_id}?token={access_token}")
    
    assert guest_order_response.status_code == 200
    guest_order_data = guest_order_response.json()
    assert guest_order_data["status"] == "payment_failed"  # Статус должен быть payment_failed
    assert guest_order_data["payment_status"] == "failed"


def test_guest_order_flow_idempotency():
    """Тест идемпотентности в flow гостевого заказа"""
    
    # Подготавливаем данные
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        
        s.execute(
            pg_insert(t_products)
            .values(id="idem-flow-product", external_id="idem-flow-product", title="Idem Flow Product")
            .on_conflict_do_nothing(index_elements=[t_products.c.id])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="idem-flow-offer", product_id="idem-flow-product", sku="idem-flow-offer")
            .on_conflict_do_nothing(index_elements=[t_offers.c.id])
        )
        s.execute(
            pg_insert(t_prices)
            .values(offer_id="idem-flow-offer", price_type="regular", amount=250.0, currency="RUB")
            .on_conflict_do_nothing(index_elements=[t_prices.c.offer_id, t_prices.c.price_type])
        )
        s.execute(
            pg_insert(t_stocks)
            .values(warehouse_id="main", offer_id="idem-flow-offer", qty=10.0)
            .on_conflict_do_nothing(index_elements=[t_stocks.c.warehouse_id, t_stocks.c.offer_id])
        )
        s.commit()
    
    order_id = f"idem-flow-order-{uuid.uuid4().hex[:8]}"
    idempotency_key = f"idem-flow-key-{uuid.uuid4().hex[:16]}"
    
    order_data = {
        "id": order_id,
        "status": "new",
        "channel": "web",
        "guest_email": "idem@example.com",
        "items": [
            {
                "offer_id": "idem-flow-offer",
                "qty": 1.0
            }
        ]
    }
    
    # Первый запрос создания заказа
    response1 = client.post(
        "/api/v1/orders",
        json=order_data,
        headers={"Idempotency-Key": idempotency_key}
    )
    
    assert response1.status_code == 201
    data1 = response1.json()
    
    # Второй запрос с тем же ключом идемпотентности
    response2 = client.post(
        "/api/v1/orders",
        json=order_data,
        headers={"Idempotency-Key": idempotency_key}
    )
    
    assert response2.status_code == 201
    data2 = response2.json()
    
    # Ответы должны быть идентичными
    assert data1 == data2
    
    # Проверяем, что заказ создался только один раз
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        orders = s.execute(t_orders.select().where(t_orders.c.id == order_id)).fetchall()
        assert len(orders) == 1
