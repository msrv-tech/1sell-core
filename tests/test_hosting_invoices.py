from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.core.app import create_app
from src.core.db import session_scope
from src.core.repositories.tenants import TenantsRepository

from test_billing_plans import PREFIX, operator, register_tenant


def invoice_terms():
    return {
        "external_number": f"INV-{uuid4().hex}",
        "plan": "pro",
        "currency": "RUB",
        "amount_kopecks": 150_000,
        "period_start": "2026-01-01T00:00:00+07:00",
        "period_end": "2026-02-01T00:00:00+07:00",
    }


@pytest.fixture
def register_invoice_tenant(register_tenant):
    registered = []

    def register(tenant_id, terms):
        register_tenant(tenant_id)
        registered.append((tenant_id, terms["external_number"]))

    yield register

    for tenant_id, external_number in registered:
        with session_scope(tenant_id=tenant_id) as session:
            session.execute(text("""
                DELETE FROM hosting_invoices
                WHERE tenant_id = :tenant_id AND external_number = :external_number
            """), {"tenant_id": tenant_id, "external_number": external_number})


def test_hosting_invoice_and_receipt(operator, register_invoice_tenant):
    shop, other, missing = (uuid4().hex for _ in range(3))
    terms = invoice_terms()
    register_invoice_tenant(shop, terms)
    register_invoice_tenant(other, terms)
    receipt = {"bank_operation_id": uuid4().hex, "amount_kopecks": terms["amount_kopecks"]}
    invoices = f"{PREFIX}/{shop}/invoices"
    other_invoices = f"{PREFIX}/{other}/invoices"

    with TestClient(create_app()) as client:
        assert client.post(invoices, json=terms).status_code == 401
        assert client.post(f"{PREFIX}/{missing}/invoices", json=terms, headers=operator).status_code == 404
        created = client.post(invoices, json=terms, headers=operator)
        assert created.status_code == 200, created.text
        invoice = created.json()
        assert invoice["status"] == "issued"
        assert invoice["tenant_id"] == shop
        assert invoice["external_number"] == terms["external_number"]
        assert invoice["paid_at"] is None
        detail = f"{invoices}/{invoice['id']}"
        assert client.get(detail, headers=operator).json() == invoice
        assert client.post(invoices, json=terms, headers=operator).json() == invoice
        change = {**terms, "amount_kopecks": 1}
        assert client.post(invoices, json=change, headers=operator).status_code == 409
        assert client.get(detail, headers=operator).json() == invoice

        foreign_detail = f"{other_invoices}/{invoice['id']}"
        spoofed = {**operator, "X-Tenant-Id": shop}
        assert client.get(foreign_detail, headers=spoofed).status_code == 404
        assert client.post(f"{foreign_detail}/receipt", json=receipt, headers=spoofed).status_code == 404
        with session_scope(tenant_id=other) as session:
            assert session.scalar(
                text("SELECT id FROM hosting_invoices WHERE tenant_id = :shop"), {"shop": shop}
            ) is None

        assert client.post(f"{detail}/receipt", json=receipt).status_code == 401
        mismatch = {**receipt, "amount_kopecks": 1}
        assert client.post(f"{detail}/receipt", json=mismatch, headers=operator).status_code == 409
        assert client.get(detail, headers=operator).json() == invoice

        paid = client.post(f"{detail}/receipt", json=receipt, headers=operator)
        assert paid.status_code == 200, paid.text
        assert paid.json() == {
            **invoice, "status": "paid", "bank_operation_id": receipt["bank_operation_id"],
            "paid_at": paid.json()["paid_at"],
        }
        assert paid.json()["paid_at"]
        assert client.post(f"{detail}/receipt", json=receipt, headers=operator).json() == paid.json()
        assert client.post(invoices, json=terms, headers=operator).json() == paid.json()
        replacement = {**receipt, "bank_operation_id": uuid4().hex}
        assert client.post(f"{detail}/receipt", json=replacement, headers=operator).status_code == 409
        assert client.get(detail, headers=operator).json() == paid.json()

        other_invoice = client.post(other_invoices, json=terms, headers=operator)
        assert other_invoice.status_code == 200, other_invoice.text
        other_detail = f"{other_invoices}/{other_invoice.json()['id']}"
        duplicate = client.post(f"{other_detail}/receipt", json=receipt, headers=operator)
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "bank_operation_already_recorded"
        assert client.get(other_detail, headers=operator).json()["status"] == "issued"
        billing = client.get(f"{PREFIX}/{shop}", headers=operator).json()
        assert billing["plan"] == "free"
        assert billing["usage"]["orders_created"] == 0

        with session_scope(tenant_id=shop) as session:
            assert TenantsRepository(session).set_enabled(shop, False) == 1

        for tenant_id in (shop, other):
            with pytest.raises(IntegrityError) as rejected:
                with session_scope(tenant_id=tenant_id) as session:
                    session.execute(text("DELETE FROM tenants WHERE id = :id"), {"id": tenant_id})
            # PostgreSQL can report RESTRICT as a restrict or foreign key violation.
            assert rejected.value.orig.pgcode in {"23001", "23503"}
            assert rejected.value.orig.diag.constraint_name == "hosting_invoices_tenant_id_fkey"

        assert client.get(detail).status_code == 401
        retained = client.get(detail, headers=operator)
        assert retained.status_code == 200, retained.text
        assert retained.json() == paid.json()
        assert client.get(other_detail, headers=operator).json() == other_invoice.json()


def test_hosting_invoice_validation(operator):
    terms = invoice_terms()
    invoices = f"{PREFIX}/default/invoices"
    with TestClient(create_app()) as client:
        for invalid in (
            {"amount_kopecks": 1.0}, {"amount_kopecks": "1"}, {"amount_kopecks": True},
            {"amount_kopecks": 0}, {"amount_kopecks": 2**63}, {"plan": "free"}, {"currency": "USD"},
            {"period_start": "2026-01-01T00:00:00"}, {"period_start": 1767225600},
            {"period_end": "2025-12-31T17:00:00Z"},
        ):
            response = client.post(invoices, json={**terms, **invalid}, headers=operator)
            assert response.status_code == 422, response.text


def test_concurrent_hosting_receipts(operator, register_invoice_tenant):
    terms = invoice_terms()
    receipt = {"bank_operation_id": uuid4().hex, "amount_kopecks": terms["amount_kopecks"]}
    with TestClient(create_app()) as client:
        receipt_urls = []
        for shop in (uuid4().hex, uuid4().hex):
            register_invoice_tenant(shop, terms)
            invoices = f"{PREFIX}/{shop}/invoices"
            response = client.post(invoices, json=terms, headers=operator)
            assert response.status_code == 200, response.text
            receipt_urls.append(f"{invoices}/{response.json()['id']}/receipt")

        def confirm_together(urls):
            barrier = Barrier(len(urls))

            def confirm(url):
                barrier.wait(timeout=10)
                return client.post(url, json=receipt, headers=operator)

            with ThreadPoolExecutor(max_workers=len(urls)) as pool:
                return list(pool.map(confirm, urls))

        responses = confirm_together(receipt_urls)
        assert sorted(response.status_code for response in responses) == [200, 409]
        winner = next(i for i, response in enumerate(responses) if response.status_code == 200)
        repeated = confirm_together([receipt_urls[winner]] * 2)
        assert [response.status_code for response in repeated] == [200, 200]
        assert all(response.json() == responses[winner].json() for response in repeated)
