from fastapi.testclient import TestClient

from src.core.app import create_app
from cart_test_utils import ensure_clean_cart, get_test_offers_for_cart, setup_test_coupons


client = TestClient(create_app())


def test_cart_workflow_by_id():
    """Тест работы с корзиной по cart_id (решение проблемы с прокси)"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer1_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб
    offer2_id = "MSN001-40"        # Кроссовки 40 - 4599 руб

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
        json={"offer_id": offer1_id, "qty": 2},
    )
    assert r2.status_code == 201
    cart_data2 = r2.json()
    assert cart_data2["total"] == 4998.0  # 2499 * 2
    assert len(cart_data2["items"]) == 1
    assert cart_data2["items"][0]["offer_id"] == offer1_id
    assert cart_data2["items"][0]["qty"] == 2

    # 3. Получаем корзину по ID
    r3 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r3.status_code == 200
    cart_data3 = r3.json()
    assert cart_data3["id"] == cart_id
    assert cart_data3["total"] == 4998.0
    assert len(cart_data3["items"]) == 1

    # 4. Обновляем количество товара по ID
    r4 = client.patch(
        f"/api/v1/cart/items/{offer1_id}?cart_id={cart_id}",
        json={"qty": 3},
    )
    assert r4.status_code == 200
    cart_data4 = r4.json()
    assert cart_data4["total"] == 7497.0  # 2499 * 3

    # 5. Добавляем второй товар по ID
    r5 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": offer2_id, "qty": 1},
    )
    assert r5.status_code == 201
    cart_data5 = r5.json()
    assert cart_data5["total"] == 12096.0  # 7497 + 4599
    assert len(cart_data5["items"]) == 2

    # 6. Удаляем товар по ID
    r6 = client.delete(
        f"/api/v1/cart/items/{offer1_id}?cart_id={cart_id}",
    )
    assert r6.status_code == 204

    # 7. Проверяем финальное состояние корзины
    r7 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r7.status_code == 200
    cart_data7 = r7.json()
    assert cart_data7["total"] == 4599.0  # только кроссовки
    assert len(cart_data7["items"]) == 1
    assert cart_data7["items"][0]["offer_id"] == offer2_id


def test_cart_workflow_by_id_with_coupons():
    """Тест работы с корзиной по cart_id с купонами"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб

    # 1. Создаем корзину и получаем её ID
    r1 = client.get("/api/v1/cart")
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]

    # 2. Добавляем товар в корзину по ID
    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": offer_id, "qty": 2},
    )
    assert r2.status_code == 201
    assert r2.json()["total"] == 4998.0

    # 3. Применяем купон по ID
    r3 = client.post(
        f"/api/v1/cart/apply-coupon?cart_id={cart_id}",
        json={"code": "SAVE10"},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 4498.2  # 4998 * 0.9

    # 4. Проверяем состояние корзины по ID (купон не сохраняется в корзине)
    r4 = client.get(f"/api/v1/cart?cart_id={cart_id}")
    assert r4.status_code == 200
    cart_data4 = r4.json()
    assert cart_data4["total"] == 4998.0  # Исходная сумма (купон не сохраняется)
    # Примечание: купоны применяются только при расчете, но не сохраняются в корзине


def test_cart_workflow_by_id_negative():
    """Тест негативных сценариев работы с корзиной по cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    # 1. Создаем корзину и получаем её ID
    r1 = client.get("/api/v1/cart")
    assert r1.status_code == 200
    cart_data = r1.json()
    cart_id = cart_data["id"]

    # 2. Пытаемся добавить несуществующий товар по ID
    r2 = client.post(
        f"/api/v1/cart/items?cart_id={cart_id}",
        json={"offer_id": "non-existent", "qty": 1},
    )
    assert r2.status_code == 422  # Validation error for invalid offer_id

    # 3. Пытаемся обновить несуществующий товар по ID
    r3 = client.patch(
        f"/api/v1/cart/items/non-existent?cart_id={cart_id}",
        json={"qty": 2},
    )
    assert r3.status_code == 404

    # 4. Пытаемся удалить несуществующий товар по ID
    r4 = client.delete(
        f"/api/v1/cart/items/non-existent?cart_id={cart_id}",
    )
    assert r4.status_code == 404

    # 5. Пытаемся применить несуществующий купон по ID
    r5 = client.post(
        f"/api/v1/cart/apply-coupon?cart_id={cart_id}",
        json={"code": "NOTFOUND"},
    )
    assert r5.status_code == 404


def test_cart_workflow_by_id_invalid_cart_id():
    """Тест работы с несуществующим cart_id"""
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    invalid_cart_id = "cart-invalid-id"

    # 1. Пытаемся получить несуществующую корзину
    r1 = client.get(f"/api/v1/cart?cart_id={invalid_cart_id}")
    assert r1.status_code == 404

    # 2. Пытаемся добавить товар в несуществующую корзину
    r2 = client.post(
        f"/api/v1/cart/items?cart_id={invalid_cart_id}",
        json={"offer_id": offer_id, "qty": 1},
    )
    assert r2.status_code == 404

    # 3. Пытаемся обновить товар в несуществующей корзине
    r3 = client.patch(
        f"/api/v1/cart/items/{offer_id}?cart_id={invalid_cart_id}",
        json={"qty": 2},
    )
    assert r3.status_code == 404

    # 4. Пытаемся удалить товар из несуществующей корзины
    r4 = client.delete(
        f"/api/v1/cart/items/{offer_id}?cart_id={invalid_cart_id}",
    )
    assert r4.status_code == 404

    # 5. Пытаемся применить купон в несуществующей корзине
    r5 = client.post(
        f"/api/v1/cart/apply-coupon?cart_id={invalid_cart_id}",
        json={"code": "SAVE10"},
    )
    assert r5.status_code == 404