import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from src.core import db
from src.core.app import create_app
from src.core.media_config import media_config
from src.core.payments.checkout_config import CheckoutPaymentConfig
from src.core.services.hosting import HostingPlan, SKU_LIMITS
from src.core.tasks.cleanup import cleanup_orphaned_media

from test_seller_memberships import seller_shops
from test_sale_terms_acceptance import configured_sale


def test_owner_publishes_versioned_sale_settings_for_own_shop(seller_shops, monkeypatch):
    (shop, other), accounts = seller_shops
    with db.session_scope(tenant_id=shop) as session:
        role = session.scalar(text("SELECT current_user"))
        session.execute(text("""
            INSERT INTO seller_memberships (tenant_id, user_id, role)
            VALUES (:tenant, :owner, 'owner'), (:tenant, :staff, 'staff')
        """), {"tenant": shop, "owner": accounts["owner_a"][1], "staff": accounts["active"][1]})
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON store_sale_terms TO {role}")
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", json.dumps({"shop-a.example.test": shop, "shop-b.example.test": other}))
    current_url = f"/api/v1/seller/shops/{shop}/sale-terms"
    another_url = f"/api/v1/seller/shops/{other}/sale-terms"
    owner = accounts["owner_a"][2]
    payload = {"expected_version": None, "settings": configured_sale()}
    client = TestClient(create_app())
    try:
        assert client.get(current_url, headers=owner).json()["version"] is None
        assert client.put(current_url, headers=accounts["active"][2], json=payload).status_code == 403
        assert client.put(another_url, headers=owner, json=payload).status_code == 403
        published = client.put(current_url, headers=owner, json=payload)
        assert published.status_code == 200, published.text
        first = published.json()
        assert first["settings"] == payload["settings"]
        assert client.put(current_url, headers=owner, json=payload).json() == first
        public = client.get("/api/v1/meta/sale-terms", headers={"Host": "shop-a.example.test"})
        assert public.headers["Cache-Control"] == "no-store"
        assert public.json() == {"tenant_id": shop, "version": first["version"],
                                 "document_url": first["document_url"], "sale_settings": first["settings"]}
        assert "sale_settings" not in client.get("/api/v1/meta/sale-terms", headers={"Host": "shop-b.example.test"}).json()

        changed = {**payload["settings"], "shipping": {"pickup": "Пункт выдачи, 3"}}
        conflict = client.put(current_url, headers=owner, json={**payload, "settings": changed})
        assert conflict.status_code == 409, conflict.text
        new_edition = client.put(current_url, headers=owner, json={
            "expected_version": first["version"], "settings": changed,
        })
        assert new_edition.status_code == 200, new_edition.text
        assert new_edition.json()["version"] != first["version"]
        assert new_edition.json()["settings"]["shipping"] == {"pickup": "Пункт выдачи, 3", "delivery": None}
    finally:
        with db.session_scope(tenant_id=shop) as session:
            session.execute(text("DELETE FROM store_sale_terms WHERE tenant_id=:tenant"), {"tenant": shop})


def test_seller_cover_replaces_photo_and_preserves_imported_gallery(seller_shops, monkeypatch, tmp_path):
    (shop_a, shop_b), accounts = seller_shops
    with db.session_scope(tenant_id=shop_a) as session:
        role = session.scalar(text("SELECT current_user"))
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON products TO {role}")
        conn.exec_driver_sql(f"GRANT SELECT ON offers, categories, prices, stocks, "
                             f"agent_stock_reservations, agent_stock_reservation_items TO {role}")
    monkeypatch.setattr(media_config, "local_path", str(tmp_path))
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", json.dumps({
        "shop-a.example.test": shop_a, "shop-b.example.test": shop_b,
    }))
    imported = "https://images.example.com/original.png"
    with db.session_scope(tenant_id=shop_a) as session:
        session.execute(text("""
            INSERT INTO seller_memberships (tenant_id, user_id, role) VALUES (:tenant, :user, 'owner')
        """), {"tenant": shop_a, "user": accounts["owner_a"][1]})
        session.execute(text("""
            INSERT INTO products (id, tenant_id, external_id, title, images)
            VALUES (:tenant, :tenant, 'photo-item', 'Photo item', :images)
        """), {"tenant": shop_a, "images": json.dumps([imported])})
    client = TestClient(create_app())
    upload = f"/api/v1/seller/shops/{shop_a}/catalog/photo"
    shop_host = {"Host": "shop-a.example.test"}
    foreign_host = {"Host": "shop-b.example.test"}
    owner = accounts["owner_a"][2]

    def png(color):
        output = BytesIO()
        Image.new("RGB", (12, 8), color).save(output, format="PNG")
        return output.getvalue()

    def post(data, headers=owner):
        return client.post(upload, headers=headers, data={"external_id": "photo-item"}, files={
            "photo": ("cover.png", data, "image/png"),
        })

    try:
        assert post(png("blue"), accounts["owner_b"][2]).status_code == 403
        assert post(b"not an image").status_code == 422
        assert post(b"0" * (900 * 1024 + 1)).status_code == 413
        assert not list(tmp_path.iterdir())
        saved = post(png("blue"))
        assert saved.status_code == 200, saved.text
        first = saved.json()["url"]
        assert first.startswith(f"/media/tenants/{shop_a.encode().hex()}/")
        assert post(png("blue")).json()["url"] == first
        assert client.get(first, headers=shop_host).headers["content-type"] == "image/webp"
        assert client.get(first, headers=foreign_host).status_code == 404
        second = post(png("red")).json()["url"]
        assert first != second
        product = client.get(f"/api/v1/catalog/products/{shop_a}", headers=shop_host)
        assert product.json()["images"] == [second, imported]
        assert product.json()["primary_image_url"] == second
        assert cleanup_orphaned_media()["deleted_count"] == 1
        assert client.get(first, headers=shop_host).status_code == 404
        assert client.get(second, headers=shop_host).status_code == 200
    finally:
        with db.session_scope(tenant_id=shop_a) as session:
            session.execute(text("DELETE FROM products WHERE tenant_id=:tenant"), {"tenant": shop_a})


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
        summary = client.get(f"{a}/hosting", headers=owner)
        assert summary.json()["plan"] == "free"
        assert summary.json()["invoices"] == []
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


def test_seller_reads_only_own_hosting_invoices_without_bank_details(seller_shops):
    (shop, other), accounts = seller_shops
    owner, staff, other_owner = (accounts[name] for name in ("owner_a", "active", "owner_b"))
    with db.session_scope(tenant_id=shop) as session:
        role = session.scalar(text("SELECT current_user"))
    now = datetime.now(timezone.utc)
    shop_invoices = (
        (shop, "next", now + timedelta(days=8), now + timedelta(days=16), False),
        (shop, "current", now - timedelta(days=1), now + timedelta(days=8), True),
        (other, "foreign", now - timedelta(days=1), now + timedelta(days=8), True),
    )
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f"GRANT SELECT ON hosting_invoices, tenant_hosting_plans, offers, products, orders TO {role}")
        conn.execute(text("""
            INSERT INTO seller_memberships (tenant_id, user_id, role)
            VALUES (:tenant, :user, :role)
        """), [{"tenant": tenant, "user": user, "role": membership} for tenant, user, membership in (
            (shop, owner[1], "owner"), (shop, staff[1], "staff"), (other, other_owner[1], "owner"),
        )])
        conn.execute(text("""
            INSERT INTO hosting_invoices (
                id, tenant_id, external_number, plan, amount_kopecks, period_start, period_end,
                bank_operation_id, paid_at, received_kopecks
            )
            VALUES (:id, :tenant, :number, 'pro', :amount, :start, :end, :operation, :paid_at, :received)
        """), [{
            "id": uuid4(), "tenant": tenant, "number": number, "amount": 999999999999999999,
            "start": start, "end": end, "operation": uuid4().hex if paid else None,
            "paid_at": now if paid else None, "received": 999999999999999999 if paid else None,
        } for tenant, number, start, end, paid in shop_invoices])

    scope = f"/api/v1/seller/shops/{shop}/hosting"
    try:
        client = TestClient(create_app())
        assert client.get(scope, headers=staff[2]).status_code == 403
        assert client.get(scope, headers=other_owner[2]).status_code == 403
        result = client.get(scope, headers=owner[2])
        assert result.status_code == 200, result.text
        assert result.headers["Cache-Control"] == "no-store"
        report = result.json()
        assert report["plan"] == "pro"
        assert report["orders_limit"] == 5000
        assert [(row["external_number"], row["period_status"]) for row in report["invoices"]] == [
            ("next", "unpaid"), ("current", "active"),
        ]
        assert report["invoices"][1]["amount_kopecks"] == "999999999999999999"
        assert set(report["invoices"][1]) == {
            "external_number", "plan", "amount_kopecks", "period_start", "period_end", "period_status",
        }
    finally:
        with db._engine.begin() as conn:
            conn.execute(text("DELETE FROM hosting_invoices WHERE tenant_id IN (:shop, :other)"), {
                "shop": shop, "other": other,
            })


def test_seller_publishes_priced_stocked_variant_atomically(seller_shops, monkeypatch):
    (shop_a, shop_b), accounts = seller_shops
    with db.session_scope(tenant_id=shop_a) as session:
        role = session.scalar(text("SELECT current_user"))
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON products, offers, prices, stocks TO {role}")
        conn.exec_driver_sql(f"GRANT SELECT ON hosting_invoices, tenant_hosting_plans, agent_stock_reservations, "
                             f"agent_stock_reservation_items TO {role}")
        conn.exec_driver_sql(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {role}")
    monkeypatch.setitem(SKU_LIMITS, HostingPlan.FREE, 1)
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", json.dumps({
        "shop-a.example.test": shop_a, "shop-b.example.test": shop_b,
    }))
    with db.session_scope(tenant_id=shop_a) as session:
        session.execute(text("""
            INSERT INTO seller_memberships (tenant_id, user_id, role)
            VALUES (:tenant, :user, 'owner')
        """), {"tenant": shop_a, "user": accounts["owner_a"][1]})

    url = f"/api/v1/seller/shops/{shop_a}/catalog"
    payload = {
        "external_id": "demo-variant", "title": "Synthetic variant",
        "offer": {"sku": "SHOP-SKU", "price": "2490.50", "stock": 3},
    }
    owner = accounts["owner_a"][2]
    client = TestClient(create_app())
    try:
        assert client.put(url, headers=accounts["owner_b"][2], json=payload).status_code == 403
        assert client.put(url, headers=owner, json={
            **payload, "offer": {**payload["offer"], "price": "12.345"},
        }).status_code == 422
        for _ in range(2):
            response = client.put(url, headers=owner, json=payload)
            assert response.status_code == 200, response.text

        rejected = client.put(url, headers=owner, json={**payload, "external_id": "over-quota"})
        assert rejected.status_code == 409
        metadata = {k: payload[k] for k in ("external_id", "title")}
        assert client.put(url, headers=owner, json=metadata).json() == metadata
        products = client.get(url, headers=owner).json()
        assert [p["external_id"] for p in products] == [payload["external_id"]]

        listing = "/api/v1/catalog/offers"
        offers = client.get(listing, headers={"Host": "shop-a.example.test"}).json()
        assert len(offers) == 1
        assert offers[0]["sku"] == payload["offer"]["sku"]
        assert offers[0]["price"]["amount"] == 2490.50
        assert offers[0]["price"]["currency"] == "RUB"
        assert offers[0]["available_quantity"] == 3
        assert client.get(listing, headers={"Host": "shop-b.example.test"}).json() == []
    finally:
        with db.session_scope(tenant_id=shop_a) as session:
            for table in ("prices", "stocks"):
                session.execute(text(f"""
                    DELETE FROM {table} WHERE offer_id IN (
                        SELECT o.id FROM offers o JOIN products p ON p.id=o.product_id WHERE p.tenant_id=:tenant
                    )
                """), {"tenant": shop_a})
            session.execute(text("""
                DELETE FROM offers WHERE product_id IN (SELECT id FROM products WHERE tenant_id=:tenant)
            """), {"tenant": shop_a})
            session.execute(text("DELETE FROM products WHERE tenant_id=:tenant"), {"tenant": shop_a})
