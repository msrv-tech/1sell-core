from uuid import uuid4

from fastapi.testclient import TestClient

from src.core.app import create_app


def test_agent_can_find_and_select_available_variants_without_login(monkeypatch):
    monkeypatch.delenv("TEST_TENANT_ID", raising=False)
    monkeypatch.setenv("API_KEYS", "catalog-import:write")
    marker = uuid4().hex
    shop = {"X-Tenant-Id": f"agent-shop-{marker}"}
    other_shop = {"X-Tenant-Id": f"other-shop-{marker}"}
    product_id, foreign_product = f"p-{marker}", f"foreign-p-{marker}"
    available, sold_out, other_warehouse, foreign_offer = (
        f"{prefix}-{marker}" for prefix in ("available", "sold-out", "other-warehouse", "foreign")
    )
    prefix = "/api/v1"

    with TestClient(create_app()) as client:
        def publish(path, headers, items):
            response = client.post(
                prefix + path,
                headers={**headers, "Authorization": "Bearer catalog-import"},
                json=items,
            )
            assert response.status_code == 200, response.text
            assert response.json()["succeeded"] == len(items), response.text

        for headers, pid in [(shop, product_id), (other_shop, foreign_product)]:
            publish("/products:batch", headers, [{"id": pid, "external_id": marker, "title": f"Trail shirt {marker}"}])

        for headers, pid, variants in [
            (shop, product_id, [(available, "M", 42.50), (sold_out, "M", 30), (other_warehouse, "L", 70)]),
            (other_shop, foreign_product, [(foreign_offer, "M", 1)]),
        ]:
            publish("/offers:batch", headers, [
                {"id": oid, "product_id": pid, "sku": oid, "attributes": {"size": {"value": size, "value_slug": size.lower()}}}
                for oid, size, _ in variants
            ])
            publish("/prices:batch", headers, [
                {"offer_id": oid, "price_type": "regular", "amount": amount, "currency": "EUR"}
                for oid, _, amount in variants
            ])

        publish("/stocks:batch", shop, [
            {"offer_id": available, "warehouse_id": "main", "qty": 2.5},
            {"offer_id": available, "warehouse_id": "secondary", "qty": 90},
            {"offer_id": sold_out, "warehouse_id": "main", "qty": 0},
            {"offer_id": other_warehouse, "warehouse_id": "secondary", "qty": 10},
        ])
        publish("/stocks:batch", other_shop, [
            {"offer_id": foreign_offer, "warehouse_id": "main", "qty": 99},
        ])

        products_path = f"{prefix}/catalog/products"
        offers_path = f"{prefix}/catalog/offers"
        search = client.get(products_path, headers=shop, params={
            "q": marker, "filters": '{"size":["m"]}', "price_max": 50,
        })
        assert search.status_code == 200, search.text
        assert [product["id"] for product in search.json()] == [product_id]

        assert client.get(f"{products_path}/{foreign_product}", headers=shop).status_code == 404
        foreign_offers = client.get(offers_path, headers=shop, params={"product_id": foreign_product})
        assert foreign_offers.status_code == 200
        assert foreign_offers.json() == []
        all_offers = client.get(offers_path, headers=shop)
        assert all_offers.status_code == 200
        assert {offer["id"] for offer in all_offers.json()} == {available, sold_out, other_warehouse}

        before = {}
        for qty in (2.5, 0):
            if qty == 0:
                publish("/stocks:batch", shop, [
                    {"offer_id": available, "warehouse_id": "main", "qty": qty},
                ])

            detail = client.get(f"{products_path}/{product_id}", headers=shop)
            listing = client.get(offers_path, headers=shop, params={"product_id": product_id})
            for response in (detail, listing):
                assert response.status_code == 200, response.text
                assert "X-Tenant-Id" in response.headers["Vary"]
                if qty:
                    before[response.url.path] = response.headers["ETag"]
                else:
                    assert response.headers["ETag"] != before[response.url.path]

            for offers in (detail.json()["offers"], listing.json()):
                assert {
                    offer["id"]: (offer["in_stock"], offer["available_quantity"]) for offer in offers
                } == {available: (qty > 0, qty), sold_out: (False, 0), other_warehouse: (False, 0)}
                selected = [
                    offer["sku"] for offer in offers
                    if offer["in_stock"]
                    and offer["price"]["currency"] == "EUR"
                    and offer["price"]["amount"] <= 50
                ]
                assert selected == ([available] if qty else [])
                candidate = next(offer for offer in offers if offer["id"] == available)
                size = candidate["attributes"]["size"]
                assert (size["value_slug"] if isinstance(size, dict) else size) == "m"
                assert candidate["sku"] == available
                assert candidate["price"]["amount"] == 42.50
