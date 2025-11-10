import uuid
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_create_guest_order_access_link():
    """Тест создания ссылки доступа к гостевому заказу"""
    # Создаём гостевой заказ
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id = f"guest-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id,
                status="new",
                channel="web",
                total=100.0,
                user_id=None,
                guest_email="guest@example.com",
                guest_phone="+1234567890",
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    # Создаём ссылку доступа
    response = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link",
        json={
            "order_id": order_id,
            "email": "guest@example.com",
            "phone": "+1234567890",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == order_id
    assert "access_token" in data
    assert "expires_at" in data
    assert "magic_link" in data
    assert order_id in data["magic_link"]
    assert data["access_token"] in data["magic_link"]

    return data["access_token"]


def test_create_guest_order_access_link_not_found():
    """Тест создания ссылки для несуществующего заказа"""
    response = client.post(
        "/api/v1/guest-orders/non-existent-order/access-link",
        json={"order_id": "non-existent-order", "email": "guest@example.com"},
    )

    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "order_not_found"


def test_create_guest_order_access_link_not_guest():
    """Тест создания ссылки для не гостевого заказа"""
    # Создаём заказ с user_id (не гостевой)
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id = f"user-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id,
                status="new",
                channel="web",
                total=100.0,
                user_id="123",
                guest_email=None,
                guest_phone=None,
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    response = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link",
        json={"order_id": order_id, "email": "user@example.com"},
    )

    assert response.status_code == 400
    data = response.json()
    assert data["error"]["code"] == "not_guest_order"


def test_create_guest_order_access_link_email_mismatch():
    """Тест создания ссылки с неправильным email"""
    # Создаём гостевой заказ
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id = f"email-mismatch-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id,
                status="new",
                channel="web",
                total=100.0,
                user_id=None,
                guest_email="correct@example.com",
                guest_phone=None,
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    response = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link",
        json={
            "order_id": order_id,
            "email": "wrong@example.com",  # Неправильный email
        },
    )

    assert response.status_code == 403
    data = response.json()
    assert data["error"]["code"] == "email_mismatch"


def test_get_guest_order_info():
    """Тест получения информации о гостевом заказе"""
    # Создаём гостевой заказ с позициями
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        order_id = f"info-guest-order-{uuid.uuid4().hex[:8]}"
        payment_id = f"info-guest-payment-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id,
                status="new",
                channel="web",
                total=200.0,
                user_id=None,
                guest_email="info@example.com",
                guest_phone="+9876543210",
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_order_items)
            .values(
                order_id=order_id,
                offer_id="KT001-104",  # Используем существующий офер
                qty=2.0,
                price=100.0,
            )
            .on_conflict_do_nothing()
        )
        s.execute(
            pg_insert(t_payments)
            .values(
                {
                    "id": payment_id,
                    "order_id": order_id,
                    "status": "pending",
                    "amount": 200.0,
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

        # Создаём токен доступа для этого заказа
        response = client.post(
            f"/api/v1/guest-orders/{order_id}/access-link",
            json={"order_id": order_id, "email": "info@example.com"},
        )
        assert response.status_code == 200
        access_token = response.json()["access_token"]

    # Получаем информацию о заказе
    response = client.get(f"/api/v1/guest-orders/{order_id}?token={access_token}")

    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == order_id
    assert data["status"] == "new"
    assert data["total"] == 200.0
    assert "created_at" in data
    assert len(data["items"]) == 1
    assert data["items"][0]["offer_id"] == "KT001-104"
    assert data["items"][0]["qty"] == 2.0
    assert data["items"][0]["price"] == 100.0
    assert data["payment_status"] == "pending"
    assert data["payment_url"] == f"/payments/{payment_id}/pay"


def test_get_guest_order_info_invalid_token():
    """Тест получения информации с невалидным токеном"""
    order_id = f"invalid-token-order-{uuid.uuid4().hex[:8]}"

    response = client.get(f"/api/v1/guest-orders/{order_id}?token=invalid-token")

    assert response.status_code == 401
    data = response.json()
    assert data["error"]["code"] == "invalid_token"


def test_get_guest_order_info_token_mismatch():
    """Тест получения информации с токеном для другого заказа"""
    # Создаём два заказа
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id1 = f"mismatch-order-1-{uuid.uuid4().hex[:8]}"
        order_id2 = f"mismatch-order-2-{uuid.uuid4().hex[:8]}"

        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id1,
                status="new",
                channel="web",
                total=100.0,
                user_id=None,
                guest_email="mismatch1@example.com",
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id2,
                status="new",
                channel="web",
                total=200.0,
                user_id=None,
                guest_email="mismatch2@example.com",
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    # Создаём токен для первого заказа
    response = client.post(
        f"/api/v1/guest-orders/{order_id1}/access-link",
        json={"order_id": order_id1, "email": "mismatch1@example.com"},
    )

    assert response.status_code == 200
    access_token = response.json()["access_token"]

    # Пытаемся использовать токен для второго заказа
    response = client.get(f"/api/v1/guest-orders/{order_id2}?token={access_token}")

    assert response.status_code == 401
    data = response.json()
    assert data["error"]["code"] == "token_mismatch"


def test_verify_guest_order_access():
    """Тест проверки токена доступа"""
    access_token = test_create_guest_order_access_link()

    # Получаем order_id из токена (в реальности это было бы в ответе)
    with session_scope() as s:
        md = MetaData()
        t_guest_access = Table("guest_order_access", md, autoload_with=s.bind)

        token_data = (
            s.execute(
                t_guest_access.select().where(
                    t_guest_access.c.access_token == access_token
                )
            )
            .mappings()
            .first()
        )

        order_id = token_data["order_id"]

    # Проверяем токен
    response = client.post(
        f"/api/v1/guest-orders/{order_id}/verify-access",
        json={"access_token": access_token},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"
    assert data["order_id"] == order_id


def test_verify_guest_order_access_invalid():
    """Тест проверки невалидного токена"""
    order_id = f"verify-invalid-order-{uuid.uuid4().hex[:8]}"

    response = client.post(
        f"/api/v1/guest-orders/{order_id}/verify-access",
        json={"access_token": "invalid-token"},
    )

    assert response.status_code == 401
    data = response.json()
    assert data["error"]["code"] == "invalid_token"


def test_guest_order_access_link_idempotency():
    """Тест идемпотентности создания ссылки доступа"""
    # Создаём гостевой заказ
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)

        order_id = f"idem-guest-order-{uuid.uuid4().hex[:8]}"
        s.execute(
            pg_insert(t_orders)
            .values(
                id=order_id,
                status="new",
                channel="web",
                total=150.0,
                user_id=None,
                guest_email="idem@example.com",
            )
            .on_conflict_do_nothing(index_elements=[t_orders.c.id])
        )
        s.commit()

    request_data = {"order_id": order_id, "email": "idem@example.com"}

    # Первый запрос
    response1 = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link", json=request_data
    )

    assert response1.status_code == 200
    data1 = response1.json()

    # Второй запрос (должен создать новую ссылку, так как идемпотентность не реализована)
    response2 = client.post(
        f"/api/v1/guest-orders/{order_id}/access-link", json=request_data
    )

    assert response2.status_code == 200
    data2 = response2.json()

    # Токены должны быть разными (каждый раз создаётся новый)
    assert data1["access_token"] != data2["access_token"]
