from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_apply_coupon_positive_and_negative():
    # Seed demo data including coupons
    r_seed = client.post("/dev/seed")
    assert r_seed.status_code == 204
    
    guest = "g-coupons"

    # добавим позицию для суммы 200 (2 * 100)
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 201
    assert r1.json()["total"] == 200.0

    # 10% скидка => 180
    r2 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "SAVE10"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["total"] == 180.0
    assert data2["discount"] == 20.0
    assert data2["applied_coupon"] == "SAVE10"

    # фиксированная скидка 50 => 150
    r3 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "FIX50"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r3.status_code == 200
    data3 = r3.json()
    assert data3["total"] == 150.0
    assert data3["discount"] == 50.0
    assert data3["applied_coupon"] == "FIX50"

    # не найден
    r4 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "NOTFOUND"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r4.status_code == 404
    error_data = r4.json()
    if "detail" in error_data:
        if isinstance(error_data["detail"], dict):
            assert "COUPON_NOT_FOUND" in error_data["detail"]["code"]
        else:
            assert "not found" in str(error_data["detail"]).lower()

    # истёк
    r5 = client.post(
        "/api/v1/cart/apply-coupon",
        json={"code": "EXPIRED"},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r5.status_code == 422
    error_data = r5.json()
    if "detail" in error_data:
        if isinstance(error_data["detail"], dict):
            assert "COUPON_EXPIRED" in error_data["detail"]["code"]
        else:
            assert "expired" in str(error_data["detail"]).lower()


