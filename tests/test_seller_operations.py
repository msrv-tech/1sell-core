import json

from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core import db
from src.core.app import create_app
from src.core.payments.checkout_config import CheckoutPaymentConfig

from test_seller_memberships import seller_shops


def test_seller_operations_are_shop_and_role_scoped(seller_shops, monkeypatch):
    (shop_a, shop_b), accounts = seller_shops
    with db.session_scope(tenant_id=shop_a) as session:
        role = session.scalar(text("SELECT current_user"))
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON products, orders, order_deliveries TO {role}")
        conn.exec_driver_sql(f"GRANT SELECT ON hosting_invoices, tenant_hosting_plans, offers TO {role}")
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", json.dumps({
        "shop-a.example.test": shop_a, "shop-b.example.test": shop_b,
    }))
    monkeypatch.setattr(
        "src.core.api.seller_operations.resolve_checkout_payment",
        lambda tenant_id, *, currency: CheckoutPaymentConfig("yookassa-test", "1", secret_ref="PRIVATE"),
    )
    a = f"/api/v1/seller/shops/{shop_a}"
    b = f"/api/v1/seller/shops/{shop_b}"
    owner = accounts["owner_a"][2]
    staff = accounts["active"][2]
    for shop, members in ((shop_a, ("owner_a", "active")), (shop_b, ("owner_b",))):
        with db.session_scope(tenant_id=shop) as session:
            session.execute(text("""
                INSERT INTO seller_memberships (tenant_id, user_id, role)
                VALUES (:tenant, :user, :role)
            """), [
                {"tenant": shop, "user": accounts[member][1], "role": "owner" if member.startswith("owner") else "staff"}
                for member in members
            ])
            session.execute(text("""
                INSERT INTO orders (id, tenant_id, status, channel)
                VALUES (:tenant, :tenant, 'paid', 'web')
            """), {"tenant": shop})
            session.execute(text("""
                INSERT INTO order_deliveries (tenant_id, order_id, shipping)
                VALUES (:tenant, :tenant, '{"address":{"display":"Synthetic address"}}')
            """), {"tenant": shop})

    try:
        client = TestClient(create_app())
        payload = {"external_id": "shared-product", "title": "Synthetic product A"}
        assert client.put(f"{a}/catalog", headers=staff, json=payload).status_code == 200
        assert client.put(f"{b}/catalog", headers=accounts["owner_b"][2], json={
            **payload, "title": "Synthetic product B",
        }).status_code == 200
        listed = client.get(f"{a}/catalog", headers=staff)
        assert listed.headers["Cache-Control"] == "no-store"
        assert [product["title"] for product in listed.json()] == [payload["title"]]
        assert client.get(f"{b}/catalog", headers={**staff, "X-Tenant-Id": shop_a}).status_code == 403
        assert client.get(f"{a}/orders", headers=staff).json()[0]["shipping"]["address"]["display"] == "Synthetic address"

        fulfillment = f"{a}/orders/{shop_a}/fulfillment"
        assert client.patch(fulfillment, headers=staff, json={"status": "delivered"}).status_code == 409
        for _ in range(2):
            assert client.patch(fulfillment, headers=staff, json={"status": "packed"}).status_code == 200
        assert client.patch(f"{a}/orders/{shop_b}/fulfillment", headers=staff, json={"status": "packed"}).status_code == 404
        assert client.get(f"{a}/orders/export", headers=staff).status_code == 403
        export = client.get(f"{a}/orders/export", headers=owner).json()
        assert [order["id"] for order in export["orders"]] == [shop_a]
        assert "shipping" not in export["orders"][0]
        assert client.get(f"{a}/domains", headers=owner).json() == ["shop-a.example.test"]
        assert client.get(f"{a}/hosting", headers=owner).json()["plan"] == "free"
        profile = f"{a}/payment-profile/check"
        assert client.post(profile, headers=staff).status_code == 403
        assert client.post(profile, headers=owner).json() == {"provider": "yookassa-test"}

        assert client.delete(f"{a}/staff/{accounts['active'][1]}", headers=owner).status_code == 204
        assert client.get(f"{a}/orders", headers=staff).status_code == 403
    finally:
        for shop in (shop_a, shop_b):
            with db.session_scope(tenant_id=shop) as session:
                session.execute(text("DELETE FROM orders WHERE tenant_id = :tenant"), {"tenant": shop})
                session.execute(text("DELETE FROM products WHERE tenant_id = :tenant"), {"tenant": shop})
