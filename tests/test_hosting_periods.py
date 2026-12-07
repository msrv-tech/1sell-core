from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.core.api import billing
from src.core.api.orders_create import persist_order
from src.core.app import create_app
from src.core.db import session_scope
from src.core.services import hosting
from src.core.tasks.hosting import collect_hosting_notifications

from test_billing_plans import PREFIX, operator, register_tenant
from test_hosting_invoices import invoice_terms, register_invoice_tenant


def test_receipt_reconciliation_and_period_boundaries(monkeypatch, operator, register_invoice_tenant):
    start = datetime.now(timezone.utc) + timedelta(days=2)

    class BillingClock(datetime):
        at = start - timedelta(days=1)

        @classmethod
        def now(cls, tz=None):
            return cls.at.astimezone(tz)

    monkeypatch.setattr(billing, "datetime", BillingClock)
    monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "saas")
    shop = uuid4().hex
    terms = {
        **invoice_terms(), "period_start": start.isoformat(),
        "period_end": (start + timedelta(days=30)).isoformat(),
    }
    register_invoice_tenant(shop, terms)
    tenant = f"{PREFIX}/{shop}"
    with TestClient(create_app()) as client:
        for _ in range(2):
            assert client.put(f"{tenant}/plan", json={"plan": "free"}, headers=operator).status_code == 200
        first = client.post(f"{tenant}/invoices", json=terms, headers=operator)
        assert first.status_code == 200, first.text
        invoice = first.json()
        receipt_url = f"{tenant}/invoices/{invoice['id']}/receipt"
        receipt = {"bank_operation_id": uuid4().hex, "amount_kopecks": terms["amount_kopecks"]}
        rejected = client.post(receipt_url, json={**receipt, "amount_kopecks": 1}, headers=operator)
        assert rejected.status_code == 409
        report_url = f"{tenant}/hosting"
        unpaid = client.get(report_url, headers=operator).json()["periods"][0]
        assert unpaid["received_kopecks"] is None
        assert unpaid["period_status"] == "unpaid"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda _: client.post(receipt_url, json=receipt, headers=operator), range(2)
            ))
        assert [result.status_code for result in results] == [200, 200]
        assert results[0].json() == results[1].json()
        report = client.get(report_url, headers=operator).json()
        assert len(report["plan_assignments"]) == 1
        assert report["plan"] == "free"
        assert len(report["periods"]) == 1
        scheduled = report["periods"][0]
        assert scheduled["period_status"] == "scheduled"
        assert scheduled["amount_kopecks"] == scheduled["received_kopecks"] == receipt["amount_kopecks"]
        assert scheduled["bank_operation_id"] == receipt["bank_operation_id"]

        renewal_terms = {
            **invoice_terms(), "plan": "enterprise", "period_start": terms["period_end"],
            "period_end": (start + timedelta(days=60)).isoformat(),
        }
        renewal = client.post(f"{tenant}/invoices", json=renewal_terms, headers=operator)
        assert renewal.status_code == 200, renewal.text
        renewal_id = renewal.json()["id"]
        order_id, export_key = f"billing-{uuid4().hex}", uuid4().hex
        try:
            with session_scope(tenant_id=shop) as session:
                session.execute(text("""
                    INSERT INTO orders (id, tenant_id, status, channel)
                    VALUES (:order, :tenant, 'new', 'web')
                """), {"order": order_id, "tenant": shop})
                session.execute(text("""
                    INSERT INTO api_keys (key, role, tenant_id, enabled)
                    VALUES (:key, 'read', :tenant, true)
                """), {"key": export_key, "tenant": shop})
            renewed = client.post(f"{tenant}/invoices/{renewal_id}/receipt", headers=operator, json={
                "bank_operation_id": uuid4().hex, "amount_kopecks": renewal_terms["amount_kopecks"],
            })
            assert renewed.status_code == 200, renewed.text
            BillingClock.at = start
            active = client.get(report_url, headers=operator).json()
            assert active["active_invoice_id"] == invoice["id"]
            assert active["plan"] == "pro"
            BillingClock.at = datetime.fromisoformat(terms["period_end"])
            active = client.get(report_url, headers=operator).json()
            assert active["active_invoice_id"] == renewal_id
            assert active["plan"] == "enterprise"
            assert [period["period_status"] for period in active["periods"]] == ["expired", "active"]
            BillingClock.at = datetime.fromisoformat(renewal_terms["period_end"])
            expired = client.get(report_url, headers=operator).json()
            assert expired["plan"] == "free"
            assert expired["active_invoice_id"] is None
            export = client.get("/api/v1/orders/export", headers={"Authorization": f"Bearer {export_key}"})
            assert export.status_code == 200, export.text
            assert [order["id"] for order in export.json()] == [order_id]
        finally:
            with session_scope(tenant_id=shop) as session:
                session.execute(text("DELETE FROM api_keys WHERE key = :key"), {"key": export_key})
                session.execute(text("DELETE FROM hosting_invoices WHERE id = :id"), {"id": renewal_id})


def test_order_quota_and_repeatable_notifications(monkeypatch, operator, register_invoice_tenant):
    shop = uuid4().hex
    now = datetime.now(timezone.utc)
    terms = {
        **invoice_terms(), "period_start": (now - timedelta(days=1)).isoformat(),
        "period_end": (now + timedelta(days=5)).isoformat(),
    }
    register_invoice_tenant(shop, terms)
    monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "saas")
    monkeypatch.setitem(hosting.ORDER_LIMITS, hosting.HostingPlan.PRO, 1)
    tenant = f"{PREFIX}/{shop}"

    def create_order(order_id):
        with session_scope(tenant_id=shop) as session:
            return persist_order(
                session, order_id=order_id, tenant_id=shop, user_id=None, final_total=0, items=[],
            )

    with TestClient(create_app()) as client:
        issued = client.post(f"{tenant}/invoices", json=terms, headers=operator)
        assert issued.status_code == 200, issued.text
        paid = client.post(f"{tenant}/invoices/{issued.json()['id']}/receipt", headers=operator, json={
            "bank_operation_id": uuid4().hex, "amount_kopecks": terms["amount_kopecks"],
        })
        assert paid.status_code == 200, paid.text
        assert create_order(f"billing-{uuid4().hex}").id
        with pytest.raises(HTTPException) as rejected:
            create_order(f"billing-{uuid4().hex}")
        assert rejected.value.detail["code"] == "hosting_order_limit_reached"

        collect_hosting_notifications()
        collect_hosting_notifications()
        report = client.get(f"{tenant}/hosting", headers=operator).json()
        assert report["periods"][0]["usage"]["orders_created"] == 1
        assert sorted(notice["kind"] for notice in report["notifications"]) == [
            "order_limit_reached", "period_ending",
        ]

        with session_scope(tenant_id=shop) as session:
            end = datetime.fromisoformat(terms["period_end"])
            hosting.record_notifications(session, shop, end)
            hosting.record_notifications(session, shop, end)
        expired = client.get(f"{tenant}/hosting", headers=operator).json()
        assert sum(notice["kind"] == "period_expired" for notice in expired["notifications"]) == 1

        monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "on-prem")
        monkeypatch.setitem(hosting.ORDER_LIMITS, hosting.HostingPlan.FREE, 0)
        assert create_order(f"billing-{uuid4().hex}").id


def test_sku_quota_allows_existing_offer_updates(monkeypatch, register_tenant):
    from src.core.api.offers_batch import OfferModel
    from src.core.repositories.offer_batch import OfferBatchRepository

    shop = uuid4().hex
    register_tenant(shop)
    monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "saas")
    monkeypatch.setitem(hosting.SKU_LIMITS, hosting.HostingPlan.FREE, 1)
    product = uuid4().hex

    try:
        with session_scope(tenant_id=shop) as session:
            session.execute(text("""
                INSERT INTO products (id, external_id, title, tenant_id)
                VALUES (:id, :id, 'Quota product', :tenant)
            """), {"id": product, "tenant": shop})
            repository = OfferBatchRepository(session, shop, "offers:batch")
            repository.upsert_offer(OfferModel(product_id=product, sku="existing"))
            repository.upsert_offer(OfferModel(product_id=product, sku="existing", barcode="123"))
            with pytest.raises(hosting.HostingSkuLimitReached):
                repository.upsert_offer(OfferModel(product_id=product, sku="new"))
            assert hosting.sku_usage(session, shop) == 1
    finally:
        with session_scope(tenant_id=shop) as session:
            session.execute(text("DELETE FROM offers WHERE product_id = :id"), {"id": product})
            session.execute(text("DELETE FROM products WHERE id = :id"), {"id": product})
