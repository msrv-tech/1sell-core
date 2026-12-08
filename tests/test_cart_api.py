from fastapi.testclient import TestClient
from sqlalchemy import text
from uuid import uuid4

from src.core.app import create_app
from src.core.db import session_scope
from cart_test_utils import ensure_clean_cart, get_test_offers_for_cart, setup_test_coupons


client = TestClient(create_app())


def test_saas_new_guest_gets_its_own_cart_and_cookie(monkeypatch):
    tenant = f"cart-isolation-{uuid4().hex}"
    monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "saas")
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", f'{{"shop.example.test":"{tenant}"}}')
    with session_scope(tenant_id=tenant) as session:
        session.execute(text("INSERT INTO tenants (id, name) VALUES (:tenant, :tenant)"), {"tenant": tenant})
        session.execute(text("INSERT INTO carts (id, tenant_id, user_id) VALUES (:id, :tenant, 'buyer')"),
                        {"id": uuid4().hex, "tenant": tenant})

    with TestClient(create_app(), base_url="https://shop.example.test") as first, \
            TestClient(create_app(), base_url="https://shop.example.test") as second:
        initial = first.get("/api/v1/cart")
        other = second.get("/api/v1/cart")
        assert initial.status_code == other.status_code == 200
        assert initial.json()["items"] == other.json()["items"] == []
        assert initial.json()["id"] != other.json()["id"]
        assert len(initial.headers.get_list("set-cookie")) == 1
        assert first.get("/api/v1/cart").json()["id"] == initial.json()["id"]
        assert second.get("/api/v1/cart").json()["id"] == other.json()["id"]


def test_cart_flow_positive_and_etag():
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    get_test_offers_for_cart()
    offer1_id = "MH003-M-Черный"  # Толстовка M черная - 2499 руб
    offer2_id = "MSN001-40"        # Кроссовки 40 - 4599 руб

    guest = "g-positivetest"
    ensure_clean_cart(guest)

    # POST add item
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer1_id, "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 201
    assert r1.json()["total"] == 4998.0  # 2499 * 2

    # GET cart and grab ETag
    r2 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    assert r2.status_code == 200
    etag = r2.headers.get("ETag")
    assert etag

    # PATCH with If-Match
    r3 = client.patch(
        f"/api/v1/cart/items/{offer1_id}",
        json={"qty": 3},
        headers={"Cookie": f"guest_token={guest}", "If-Match": etag},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 7497.0  # 2499 * 3

    # POST add second item
    r4 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer2_id, "qty": 1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r4.status_code == 201
    assert r4.json()["total"] == 12096.0  # 7497 + 4599

    # GET final cart
    r5 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    assert r5.status_code == 200
    cart_data = r5.json()
    assert cart_data["total"] == 12096.0
    assert len(cart_data["items"]) == 2

    # DELETE item
    r6 = client.delete(
        f"/api/v1/cart/items/{offer1_id}",
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r6.status_code == 204

    # GET cart after deletion
    r7 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    assert r7.status_code == 200
    assert r7.json()["total"] == 4599.0  # только кроссовки


def test_cart_flow_negative():
    # Настраиваем тестовые купоны
    setup_test_coupons()
    
    # Получаем тестовые оферы
    get_test_offers_for_cart()
    offer_id = "MH003-M-Черный"

    guest = "g-negativetest"
    ensure_clean_cart(guest)

    # POST add item with invalid offer_id
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "invalid-offer", "qty": 1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 422  # Validation error for invalid offer_id

    # POST add item with negative qty
    r2 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": offer_id, "qty": -1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r2.status_code == 400  # Bad request for negative quantity

    # PATCH non-existent item
    r3 = client.patch(
        "/api/v1/cart/items/non-existent",
        json={"qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r3.status_code == 404

    # DELETE non-existent item
    r4 = client.delete(
        "/api/v1/cart/items/non-existent",
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r4.status_code == 404
