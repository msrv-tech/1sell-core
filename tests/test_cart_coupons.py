from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_apply_coupon_positive_and_negative():
    client.post("/dev/seed")
    guest = "g-coupons"

    # добавим позицию для суммы 200
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 201

    # 10% скидка => 180
    r2 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "SAVE10"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r2.status_code == 200
    assert r2.json()["total"] == 180.0

    # фиксированная скидка 50 => 150
    r3 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "FIX50"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 150.0

    # не найден
    r4 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "NOTFOUND"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r4.status_code == 404

    # истёк
    r5 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "EXPIRED"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r5.status_code == 422


