from fastapi.testclient import TestClient

from src.core.app import create_app
from cart_test_utils import ensure_clean_cart, get_test_offers_for_cart, setup_test_coupons


client = TestClient(create_app())


def test_apply_coupon_positive_and_negative():
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    test_offers = get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб
    
    guest = "g-coupons"
    ensure_clean_cart(guest)

    # добавим позицию для суммы 4998 (2 * 2499)
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer_id, "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 201
    assert r1.json()["total"] == 4998.0

    # 10% скидка => 4498.2 (округление до 4498)
    r2 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "SAVE10"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r2.status_code == 200
    assert r2.json()["total"] == 4498.2  # 4998 * 0.9

    # фиксированная скидка 50 => 4948
    r3 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "FIX50"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 4948.0  # 4998 - 50

    # истекший купон
    r4 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "EXPIRED"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r4.status_code == 422  # Validation error for expired coupon

    # несуществующий купон
    r5 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "NOTFOUND"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r5.status_code == 404