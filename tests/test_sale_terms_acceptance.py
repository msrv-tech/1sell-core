from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.core.api.sale_terms import SaleTermsRepository
from src.core.db import session_scope

from test_agent_checkout import PREFIX, checkout, grant, headers, quote


DOCUMENT = "https://example.test/offer-v1"


def configured_sale():
    return {
        "seller": {
            "name": "Тестовый продавец", "inn": "7700000000", "registrationNumber": "1000000000000",
            "address": "Улица, 1", "email": "seller@example.com",
        },
        "documents": {
            kind: f"https://example.test/{kind}" for kind in ("offer", "payment", "delivery", "returns")
        },
        "shipping": {"delivery": {"fee": "250.00", "description": "По городу в рабочие дни"}, "pickup": "Пункт выдачи, 2"},
    }


@pytest.fixture
def store_terms(checkout):
    _, shop, _, _ = checkout
    with session_scope(tenant_id=shop) as session:
        session.execute(text("""
            INSERT INTO store_sale_terms (tenant_id, version, document_url)
            VALUES (:shop, 'v1', :document)
        """), {"shop": shop, "document": DOCUMENT})
    yield checkout
    with session_scope(tenant_id=shop) as session:
        session.execute(text("DELETE FROM store_sale_terms WHERE tenant_id = :shop"), {"shop": shop})


def acceptance(shop, version="v1"):
    return {"sale_terms_acceptance": {"tenantId": shop, "version": version}}


def order_payload(offer, order_id):
    return {
        "id": order_id,
        "items": [{"offer_id": offer, "qty": 1}],
        "shipping": {
            "address": {"display": "Test street 15, apartment 4"},
            "meta": {"country": "RU", "postal_code": "123456", "city": "Test city"},
        },
    }


def order_headers(shop):
    return {"X-Tenant-Id": shop, "Authorization": "Bearer integration-key"}


def test_order_acceptance_and_delivery_are_atomic(store_terms, monkeypatch):
    client, shop, offer, _ = store_terms
    order_id = uuid4().hex
    payload = order_payload(offer, order_id)
    url = "/api/v1/orders"
    auth = order_headers(shop)
    fields = {"id": order_id, "shop": shop}
    try:
        terms_url = "/api/v1/meta/sale-terms"
        terms = client.get(terms_url, headers=auth)
        assert terms.headers["Cache-Control"] == "no-store"
        assert terms.json() == {"tenant_id": shop, "version": "v1", "document_url": DOCUMENT}
        assert client.get(terms_url, headers=order_headers(f"other-{shop}")).json()["version"] is None
        assert client.post(url, headers=auth, json=payload).status_code == 409
        with monkeypatch.context() as patch:
            original = SaleTermsRepository.record

            def fail_after_record(self, *args, **kwargs):
                original(self, *args, **kwargs)
                raise HTTPException(503, detail="synthetic transaction failure")

            patch.setattr(SaleTermsRepository, "record", fail_after_record)
            failed = client.post(url, headers=auth, json={**payload, **acceptance(shop)})
            assert failed.status_code == 503, failed.text

        with session_scope(tenant_id=shop) as session:
            for table, key in (
                ("orders", "id"), ("order_items", "order_id"),
                ("sale_terms_acceptances", "order_id"), ("order_deliveries", "order_id"),
            ):
                assert session.scalar(text(
                    f"SELECT count(*) FROM {table} WHERE {key} = :id"
                ), fields) == 0

        response = client.post(url, headers=auth, json={**payload, **acceptance(shop)})
        assert response.status_code == 201, response.text
        with session_scope(tenant_id=shop) as session:
            session.execute(text("""
                UPDATE store_sale_terms SET version = 'v2', document_url = 'https://example.test/offer-v2'
                WHERE tenant_id = :shop
            """), fields)
        assert client.get(terms_url, headers=auth).json()["version"] == "v2"
        assert client.post(url, headers=auth, json={**payload, **acceptance(shop)}).json() == response.json()
        assert client.post(url, headers=auth, json={**payload, **acceptance(shop, "v2")}).status_code == 409
        with session_scope(tenant_id=shop) as session:
            recorded = SaleTermsRepository(session, shop).find(order_id=order_id)
            assert recorded.version == "v1"
            assert recorded.document_url == DOCUMENT
            assert recorded.accepted_at.isoformat() == response.json()["created_at"]
            assert set(recorded) == {
                "id", "tenant_id", "order_id", "quote_id", "version", "document_url", "accepted_at", "request_hash", "settings",
            }
            assert session.scalar(text("""
                SELECT shipping FROM order_deliveries WHERE tenant_id = :shop AND order_id = :id
            """), fields) == payload["shipping"]

        other_shop = f"other-{shop}"
        with pytest.raises(IntegrityError):
            with session_scope(tenant_id=other_shop) as session:
                session.execute(text("""
                    INSERT INTO order_deliveries (tenant_id, order_id, shipping)
                    VALUES (:other, :id, '{}'::jsonb)
                """), {**fields, "other": other_shop})
        with pytest.raises(IntegrityError):
            with session_scope(tenant_id=other_shop) as session:
                session.execute(text("""
                    INSERT INTO sale_terms_acceptances (tenant_id, order_id, version, document_url, accepted_at)
                    VALUES (:other, :id, 'v1', :document, now())
                """), {**fields, "other": other_shop, "document": DOCUMENT})
    finally:
        with session_scope(tenant_id=shop) as session:
            session.execute(text("DELETE FROM order_items WHERE tenant_id = :shop AND order_id = :id"), fields)
            session.execute(text("DELETE FROM orders WHERE tenant_id = :shop AND id = :id"), fields)


def test_quote_acceptance_checks_buyer_shop_and_version(store_terms, monkeypatch):
    client, shop, _, marker = store_terms
    buyer_token = f"buyer-123-{marker}"
    buyer = headers(shop, buyer_token)
    subject = quote(client, shop, grant(client, shop, buyer_token))["id"]
    url = f"{PREFIX}/quotes/{subject}/confirm"
    body = acceptance(shop)
    assert client.post(url, headers=buyer).status_code == 409
    assert client.post(url, headers=headers(shop, f"buyer-456-{marker}"), json=body).status_code == 404
    assert client.post(url, headers=headers(f"other-{shop}", buyer_token), json=body).status_code == 404
    assert client.post(url, headers=buyer, json=acceptance(f"other-{shop}")).status_code == 409

    def fail_confirmation(*args):
        raise HTTPException(503, detail="synthetic confirmation failure")

    with monkeypatch.context() as patch:
        patch.setattr("src.core.api.agent_checkout.AgentCheckoutRepository.confirm_quote", fail_confirmation)
        assert client.post(url, headers=buyer, json=body).status_code == 503
    with session_scope(tenant_id=shop) as session:
        assert SaleTermsRepository(session, shop).find(quote_id=subject) is None
        assert session.scalar(text("""
            SELECT confirmed_at FROM agent_checkout_quotes WHERE id = :id AND tenant_id = :shop
        """), {"id": subject, "shop": shop}) is None

    response = client.post(url, headers=buyer, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["X-Sale-Terms-Version"] == "v1"
    assert client.get(url.removesuffix("/confirm"), headers=buyer).headers["X-Sale-Terms-Version"] == "v1"
    assert client.post(url, headers=buyer, json=body).json() == response.json()
    assert client.post(url, headers=buyer, json=acceptance(shop, "v2")).status_code == 409
    with session_scope(tenant_id=shop) as session:
        recorded = SaleTermsRepository(session, shop).find(quote_id=subject)
        assert recorded.version == "v1"
        assert recorded.document_url == DOCUMENT
        assert recorded.accepted_at == session.scalar(text("""
            SELECT confirmed_at FROM agent_checkout_quotes WHERE id = :id AND tenant_id = :shop
        """), {"id": subject, "shop": shop})


def test_saved_address_must_belong_to_order_user_and_shop(store_terms):
    client, shop, offer, marker = store_terms
    other_shop = f"other-{shop}"
    order_id = uuid4().hex
    with session_scope(tenant_id=shop) as session:
        user_id = session.scalar(text("""
            INSERT INTO users (email, is_confirmed) VALUES (:email, true) RETURNING id
        """), {"email": f"{marker}@example.test"})
    try:
        addresses = {}
        for address_shop in (shop, other_shop):
            with session_scope(tenant_id=address_shop) as session:
                addresses[address_shop] = session.scalar(text("""
                    INSERT INTO user_addresses (user_id, tenant_id, display, country, city)
                    VALUES (:user, :shop, 'Saved street 10', 'RU', 'Test city') RETURNING id
                """), {"user": user_id, "shop": address_shop})
        payload = {"id": order_id, "items": [{"offer_id": offer, "qty": 1}], **acceptance(shop)}
        url = "/api/v1/orders"
        owner = {**order_headers(shop), "X-User-Id": str(user_id)}
        stranger = {**owner, "X-User-Id": str(user_id + 1)}
        assert client.post(url, headers=stranger, json={
            **payload, "shipping_address_id": addresses[shop],
        }).status_code == 404
        assert client.post(url, headers=owner, json={
            **payload, "shipping_address_id": addresses[other_shop],
        }).status_code == 404
        created = client.post(url, headers=owner, json={
            **payload, "shipping_address_id": addresses[shop],
        })
        assert created.status_code == 201, created.text
        assert created.json()["shipping_address_id"] == addresses[shop]
        with session_scope(tenant_id=shop) as session:
            delivery = session.execute(text("""
                SELECT shipping_address_id, shipping
                FROM order_deliveries WHERE tenant_id = :shop AND order_id = :id
            """), {"shop": shop, "id": order_id}).one()
            assert delivery.shipping_address_id == addresses[shop]
            assert delivery.shipping == {
                "address": {"display": "Saved street 10"},
                "meta": {"country": "RU", "city": "Test city"},
            }
    finally:
        with session_scope(tenant_id=shop) as session:
            fields = {"shop": shop, "id": order_id, "user": user_id}
            session.execute(text("DELETE FROM order_items WHERE tenant_id = :shop AND order_id = :id"), fields)
            session.execute(text("DELETE FROM orders WHERE tenant_id = :shop AND id = :id"), fields)
            session.execute(text("DELETE FROM users WHERE id = :user"), fields)
