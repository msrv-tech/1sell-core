from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert


client = TestClient(create_app())


def test_patch_cart_item_by_id():
    """Тест PATCH /cart/items/{offer_id} с cart_id"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину и добавляем товар
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
    )
    assert r1.status_code == 201
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_data["total"] == 200.0

    # 2. Обновляем количество товара через PATCH с cart_id
    r2 = client.patch(
        f"/api/v1/cart/items/p-100-s?cart_id={cart_id}",
        json={"qty": 5},
    )
    assert r2.status_code == 200
    updated_data = r2.json()
    assert updated_data["id"] == cart_id
    assert updated_data["total"] == 500.0
    assert len(updated_data["items"]) == 1
    assert updated_data["items"][0]["qty"] == 5

    # 3. Проверяем что изменения сохранились
    r3 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r3.status_code == 200
    final_data = r3.json()
    assert final_data["total"] == 500.0
    assert final_data["items"][0]["qty"] == 5


def test_delete_cart_item_by_id():
    """Тест DELETE /cart/items/{offer_id} с cart_id"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину и добавляем товары
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
    )
    assert r1.status_code == 201
    cart_id = r1.json()["id"]

    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": "p-100-m", "qty": 1},
    )
    assert r2.status_code == 201
    assert r2.json()["total"] == 310.0  # 200 + 110

    # 2. Удаляем один товар через DELETE с cart_id
    r3 = client.delete(f"/api/v1/cart/items/p-100-s?cart_id={cart_id}")
    assert r3.status_code == 204

    # 3. Проверяем что товар удален
    r4 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r4.status_code == 200
    final_data = r4.json()
    assert final_data["total"] == 110.0  # только p-100-m
    assert len(final_data["items"]) == 1
    assert final_data["items"][0]["offer_id"] == "p-100-m"


def test_apply_coupon_by_id():
    """Тест POST /cart/apply-coupon с cart_id"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину и добавляем товар
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
    )
    assert r1.status_code == 201
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_data["total"] == 200.0

    # 2. Применяем купон через apply_coupon с cart_id
    r2 = client.post(
        f"/api/v1/cart/apply-coupon?cart_id={cart_id}",
        json={"code": "SAVE10"},
    )
    assert r2.status_code == 200
    coupon_data = r2.json()
    assert coupon_data["id"] == cart_id
    assert coupon_data["total"] == 180.0  # 200 - 20 (10%)
    assert coupon_data["discount"] == 20.0
    assert coupon_data["applied_coupon"] == "SAVE10"

    # 3. Проверяем что купон применился (купоны не сохраняются в корзине, только применяются динамически)
    r3 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r3.status_code == 200
    final_data = r3.json()
    # После применения купона корзина возвращается без информации о купоне (это нормально)
    assert final_data["total"] == 200.0  # исходная сумма без скидки
    assert final_data["discount"] is None
    assert final_data["applied_coupon"] is None


def test_cart_operations_backward_compatibility():
    """Тест что старые методы без cart_id продолжают работать"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем корзину через cookie
    r1 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-789"})
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]

    # 2. Добавляем товар через cookie
    r2 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        cookies={"guest_token": "test-guest-789"},
    )
    assert r2.status_code == 201
    assert r2.json()["total"] == 200.0

    # 3. Обновляем товар через cookie (старый способ)
    r3 = client.patch(
        "/api/v1/cart/items/p-100-s",
        json={"qty": 3},
        cookies={"guest_token": "test-guest-789"},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 300.0

    # 4. Удаляем товар через cookie (старый способ)
    r4 = client.delete(
        "/api/v1/cart/items/p-100-s",
        cookies={"guest_token": "test-guest-789"},
    )
    assert r4.status_code == 204

    # 5. Проверяем что корзина пустая
    r5 = client.get("/api/v1/cart", cookies={"guest_token": "test-guest-789"})
    assert r5.status_code == 200
    assert r5.json()["total"] == 0.0
    assert len(r5.json()["items"]) == 0


def test_cart_id_takes_priority_over_cookies():
    """Тест что cart_id имеет приоритет над cookies в PATCH/DELETE"""
    # Seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    # 1. Создаем две разные корзины
    r1 = client.get("/api/v1/cart", cookies={"guest_token": "cookie-cart"})
    cookie_cart_id = r1.json()["id"]
    
    r2 = client.get("/api/v1/cart")
    id_cart_id = r2.json()["id"]

    # 2. Добавляем товары в обе корзины
    client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        cookies={"guest_token": "cookie-cart"},
    )
    
    client.post(
        f"/api/v1/cart/items?cart_id={id_cart_id}",
        json={"offer_id": "p-100-m", "qty": 1},
    )

    # 3. Пытаемся изменить cookie-корзину, но передаем cart_id другой корзины
    r3 = client.patch(
        f"/api/v1/cart/items/p-100-s?cart_id={id_cart_id}",
        json={"qty": 5},
        cookies={"guest_token": "cookie-cart"},  # cookie указывает на другую корзину
    )
    assert r3.status_code == 404  # p-100-s нет в id_cart_id корзине

    # 4. Проверяем что cookie-корзина не изменилась
    r4 = client.get("/api/v1/cart", cookies={"guest_token": "cookie-cart"})
    assert r4.json()["total"] == 200.0  # не изменилась

    # 5. Проверяем что id-корзина тоже не изменилась
    r5 = client.get(f"/api/v1/cart?cart_id={id_cart_id}")
    assert r5.json()["total"] == 110.0  # p-100-m
