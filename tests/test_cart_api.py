from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def ensure_clean_cart(guest_token: str) -> None:
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        rows = s.execute(
            t_carts.select().where(t_carts.c.guest_token == guest_token)
        ).mappings().all()
        for r in rows:
            s.execute(t_items.delete().where(t_items.c.cart_id == r["id"]))
            s.execute(t_carts.delete().where(t_carts.c.id == r["id"]))
        s.commit()


def test_cart_flow_positive_and_etag():
    # seed demo data
    r = client.post("/dev/seed")
    assert r.status_code == 204

    guest = "g-positivetest"
    ensure_clean_cart(guest)

    # POST add item
    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 201
    assert r1.json()["total"] == 200.0

    # GET cart and grab ETag
    r2 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    assert r2.status_code == 200
    etag = r2.headers.get("ETag")
    assert etag

    # PATCH with If-Match
    r3 = client.patch(
        "/api/v1/cart/items/p-100-s",
        json={"qty": 3},
        headers={"Cookie": f"guest_token={guest}", "If-Match": etag},
    )
    assert r3.status_code == 200
    assert r3.json()["total"] == 300.0

    # DELETE with new ETag
    r4 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    etag2 = r4.headers.get("ETag")
    r5 = client.delete(
        "/api/v1/cart/items/p-100-s",
        headers={"Cookie": f"guest_token={guest}", "If-Match": etag2},
    )
    assert r5.status_code == 204

    # final GET
    r6 = client.get("/api/v1/cart", headers={"Cookie": f"guest_token={guest}"})
    assert r6.status_code == 200
    assert r6.json()["items"] == []
    assert r6.json()["total"] == 0.0


def test_cart_insufficient_stock_and_price_validation():
    # seed ensures price and stock exists; then make stock 0 to trigger 422
    r = client.post("/dev/seed")
    assert r.status_code == 204

    md = MetaData()
    with session_scope() as s:
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        # зануляем остаток
        s.execute(t_stocks.update().where(t_stocks.c.offer_id == "p-100-s").values(qty=0))

    guest = "g-negativetest"
    ensure_clean_cart(guest)

    r1 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r1.status_code == 422
    body = r1.json()
    assert body.get("error", {}).get("code") == "insufficient_stock"

    # отсутствующий offer
    r2 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "unknown-offer", "qty": 1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r2.status_code == 422

    # ETag конфликт
    r3 = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-200-42", "qty": 1},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r3.status_code == 201
    # берём старый ETag и шлём неверный
    r4 = client.get(
        "/api/v1/cart",
        headers={"Cookie": f"guest_token={guest}"},
    )
    bad_etag = 'W/"-1"'
    r5 = client.patch(
        "/api/v1/cart/items/p-200-42",
        json={"qty": 2},
        headers={"Cookie": f"guest_token={guest}", "If-Match": bad_etag},
    )
    assert r5.status_code == 409
