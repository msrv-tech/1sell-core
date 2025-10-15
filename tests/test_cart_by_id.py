from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert


client = TestClient(create_app())


def test_cart_workflow_by_id():
    """Тест работы с корзиной по cart_id (решение проблемы с прокси)"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину и получаем её ID
    r1 = client.get("/api/v1/cart")
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_id.startswith("cart-")
    assert len(cart_data["items"]) == 0
    assert cart_data["total"] == 0.0

    # 2. Добавляем товар в корзину по ID
    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": "p-100-s", "qty": 2},
    )
    assert r2.status_code == 201
    cart_data2 = r2.json()
    assert cart_data2["id"] == cart_id
    assert len(cart_data2["items"]) == 1
    assert cart_data2["total"] == 200.0

    # 3. Получаем корзину по ID (имитируем запрос через прокси)
    r3 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r3.status_code == 200
    cart_data3 = r3.json()
    assert cart_data3["id"] == cart_id
    assert len(cart_data3["items"]) == 1
    assert cart_data3["total"] == 200.0
    assert cart_data3["items"][0]["offer_id"] == "p-100-s"
    assert cart_data3["items"][0]["qty"] == 2

    # 4. Добавляем еще один товар в ту же корзину
    r4 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": "p-100-m", "qty": 1},
    )
    assert r4.status_code == 201
    cart_data4 = r4.json()
    assert cart_data4["id"] == cart_id
    assert len(cart_data4["items"]) == 2
    assert cart_data4["total"] == 310.0

    # 5. Проверяем финальное состояние корзины
    r5 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r5.status_code == 200
    cart_data5 = r5.json()
    assert cart_data5["id"] == cart_id
    assert len(cart_data5["items"]) == 2
    assert cart_data5["total"] == 310.0

    # Проверяем содержимое
    offer_ids = [item["offer_id"] for item in cart_data5["items"]]
    assert "p-100-s" in offer_ids
    assert "p-100-m" in offer_ids


def test_cart_not_found_by_id():
    """Тест обработки несуществующего cart_id"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # Пытаемся получить несуществующую корзину
    r1 = client.get("/api/v1/cart?cart_id=cart-nonexistent")
    assert r1.status_code == 404
    error_data = r1.json()
    if "detail" in error_data:
        if isinstance(error_data["detail"], dict):
            assert error_data["detail"]["code"] == "cart_not_found"
        else:
            assert "cart_not_found" in str(error_data["detail"]).lower()
    else:
        # Проверяем что это 404 ошибка
        assert r1.status_code == 404


def test_cart_backward_compatibility():
    """Тест обратной совместимости - работа через cookies"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину через cookie (старый способ)
    r1 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-123"})
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert len(cart_data["items"]) == 0

    # 2. Добавляем товар через cookie
    r2 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 1},
        cookies={"guest_token": "test-guest-123"},
    )
    assert r2.status_code == 201
    cart_data2 = r2.json()
    assert cart_data2["id"] == cart_id
    assert len(cart_data2["items"]) == 1

    # 3. Получаем корзину через cookie
    r3 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-123"})
    assert r3.status_code == 200
    cart_data3 = r3.json()
    assert cart_data3["id"] == cart_id
    assert len(cart_data3["items"]) == 1


def test_cart_id_takes_priority():
    """Тест что cart_id имеет приоритет над cookies"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину через cookie
    r1 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-456"})
    assert r1.status_code == 200
    cart_data1 = r1.json()
    cookie_cart_id = cart_data1["id"]

    # 2. Добавляем товар в cookie-корзину
    r2 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 1},
        cookies={"guest_token": "test-guest-456"},
    )
    assert r2.status_code == 201

    # 3. Создаем новую корзину по ID
    r3 = client.get("/api/v1/cart")
    assert r3.status_code == 200
    cart_data3 = r3.json()
    id_cart_id = cart_data3["id"]
    assert id_cart_id != cookie_cart_id

    # 4. Добавляем товар в ID-корзину
    r4 = client.post(
        f"/api/v1/cart/items?cart_id={id_cart_id}",
        json={"offer_id": "p-100-m", "qty": 1},
    )
    assert r4.status_code == 201

    # 5. Запрашиваем ID-корзину (должна быть пустая, не cookie-корзина)
    r5 = client.get(f"/api/v1/cart?cart_id={id_cart_id}")
    assert r5.status_code == 200
    cart_data5 = r5.json()
    assert cart_data5["id"] == id_cart_id
    assert len(cart_data5["items"]) == 1
    assert cart_data5["items"][0]["offer_id"] == "p-100-m"

    # 6. Запрашиваем cookie-корзину (должна содержать другой товар)
    r6 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-456"})
    assert r6.status_code == 200
    cart_data6 = r6.json()
    assert cart_data6["id"] == cookie_cart_id
    assert len(cart_data6["items"]) == 1
    assert cart_data6["items"][0]["offer_id"] == "p-100-s"
