from fastapi.testclient import TestClient

from src.core.app import create_app
from cart_test_utils import ensure_clean_cart, get_test_offers_for_cart, setup_test_coupons


client = TestClient(create_app())


def test_patch_cart_item_by_id():
    """Тест PATCH /cart/items/{offer_id} с cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб

    # 1. Создаем корзину и добавляем товар
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer_id, "qty": 2},
    )
    assert r1.status_code == 201
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_data["total"] == 4998.0  # 2499 * 2

    # 2. Обновляем количество товара через PATCH с cart_id
    r2 = client.patch(
        f"/api/v1/cart/items/{offer_id}?cart_id={cart_id}",
        json={"qty": 5},
    )
    assert r2.status_code == 200
    cart_data2 = r2.json()
    assert cart_data2["total"] == 12495.0  # 2499 * 5

    # 3. Проверяем, что товар обновился
    r3 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r3.status_code == 200
    cart_data3 = r3.json()
    assert cart_data3["total"] == 12495.0
    assert len(cart_data3["items"]) == 1
    assert cart_data3["items"][0]["qty"] == 5


def test_patch_cart_item_by_id_not_found():
    """Тест PATCH /cart/items/{offer_id} с несуществующим товаром"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    # 1. Создаем корзину
    r1 = client.get("/api/v1/cart")
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]

    # 2. Пытаемся обновить несуществующий товар
    r2 = client.patch(
        f"/api/v1/cart/items/non-existent?cart_id={cart_id}",
        json={"qty": 5},
    )
    assert r2.status_code == 404


def test_patch_cart_item_by_id_invalid_cart():
    """Тест PATCH /cart/items/{offer_id} с несуществующим cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    invalid_cart_id = "cart-invalid-id"

    # Пытаемся обновить товар в несуществующей корзине
    r1 = client.patch(
        f"/api/v1/cart/items/{offer_id}?cart_id={invalid_cart_id}",
        json={"qty": 5},
    )
    assert r1.status_code == 404


def test_delete_cart_item_by_id():
    """Тест DELETE /cart/items/{offer_id} с cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer1_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб
    offer2_id = "MSN001-42"        # Кроссовки 42 - 4599 руб

    # 1. Создаем корзину и добавляем два товара
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer1_id, "qty": 2},
    )
    assert r1.status_code == 201
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_data["total"] == 4998.0

    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": offer2_id, "qty": 1},
    )
    assert r2.status_code == 201
    assert r2.json()["total"] == 9597.0  # 4998 + 4599

    # 2. Удаляем первый товар через DELETE с cart_id
    r3 = client.delete(
        f"/api/v1/cart/items/{offer1_id}?cart_id={cart_id}",
    )
    assert r3.status_code == 204

    # 3. Проверяем, что товар удалился
    r4 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r4.status_code == 200
    cart_data4 = r4.json()
    assert cart_data4["total"] == 4599.0  # только кроссовки
    assert len(cart_data4["items"]) == 1
    assert cart_data4["items"][0]["offer_id"] == offer2_id


def test_delete_cart_item_by_id_not_found():
    """Тест DELETE /cart/items/{offer_id} с несуществующим товаром"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    # 1. Создаем корзину
    r1 = client.get("/api/v1/cart")
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]

    # 2. Пытаемся удалить несуществующий товар
    r2 = client.delete(
        f"/api/v1/cart/items/non-existent?cart_id={cart_id}",
    )
    assert r2.status_code == 404


def test_delete_cart_item_by_id_invalid_cart():
    """Тест DELETE /cart/items/{offer_id} с несуществующим cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    invalid_cart_id = "cart-invalid-id"

    # Пытаемся удалить товар из несуществующей корзины
    r1 = client.delete(
        f"/api/v1/cart/items/{offer_id}?cart_id={invalid_cart_id}",
    )
    assert r1.status_code == 404


def test_patch_and_delete_cart_item_by_id_workflow():
    """Тест полного workflow PATCH и DELETE с cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer1_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб
    offer2_id = "MSN001-42"        # Кроссовки 42 - 4599 руб

    # 1. Создаем корзину и добавляем товары
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer1_id, "qty": 2},
    )
    assert r1.status_code == 201
    cart_data = r1.json()
    cart_id = cart_data["id"]
    assert cart_data["total"] == 4998.0

    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": offer2_id, "qty": 1},
    )
    assert r2.status_code == 201
    assert r2.json()["total"] == 9597.0

    # 2. Обновляем количество первого товара
    r3 = client.patch(
        f"/api/v1/cart/items/{offer1_id}?cart_id={cart_id}",
        json={"qty": 3},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 12096.0  # 7497 + 4599

    # 3. Удаляем второй товар
    r4 = client.delete(
        f"/api/v1/cart/items/{offer2_id}?cart_id={cart_id}",
    )
    assert r4.status_code == 204

    # 4. Проверяем финальное состояние
    r5 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r5.status_code == 200
    cart_data5 = r5.json()
    assert cart_data5["total"] == 7497.0  # только толстовка
    assert len(cart_data5["items"]) == 1
    assert cart_data5["items"][0]["offer_id"] == offer1_id
    assert cart_data5["items"][0]["qty"] == 3