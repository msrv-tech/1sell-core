"""Tenant-scoped operations for the seller cabinet."""

from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text

from ..db import session_scope
from ..mw.auth import SELLER_PREFIX
from ..mw.tenant import verified_domains
from ..payments.checkout_config import resolve_checkout_payment
from ..repositories.agent_stock import WAREHOUSE
from ..repositories.offer_batch import OfferBatchRepository
from ..repositories.products_batch import ProductBatchRepository
from ..services import hosting
from ..services.seller_memberships import lock_active_shop, require_membership, seller_error
from .offers_batch import OfferModel
from .prices_batch import PriceModel
from .seller_memberships import SellerUser, TenantId
from .stocks_batch import StockModel

router = APIRouter(prefix=f"{SELLER_PREFIX}/shops", tags=["seller"])
Page = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@contextmanager
def seller_session(tenant_id, user_id, operation, *, write=False, allocate_sku=False):
    with session_scope(tenant_id=tenant_id) as session:
        if allocate_sku:
            # Checkout also takes the hosting lock before locking inventory.
            hosting.lock_hosting(session, tenant_id)
        if write:
            lock_active_shop(session, tenant_id)
        require_membership(session, tenant_id, user_id, operation)
        yield session


class StorefrontOfferEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    stock: int = Field(ge=0, le=999_999_999, strict=True)


class ProductEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    offer: StorefrontOfferEdit | None = None


@router.get("/{tenant_id}/catalog")
def catalog(tenant_id: TenantId, user_id: SellerUser, limit: Page = 50, offset: Offset = 0):
    with seller_session(tenant_id, user_id, "catalog.read") as session:
        rows = session.execute(text("""
            SELECT id, external_id, title FROM products
            WHERE tenant_id = :tenant
            ORDER BY external_id, id LIMIT :limit OFFSET :offset
        """), {"tenant": tenant_id, "limit": limit, "offset": offset}).mappings().all()
        return [dict(row) for row in rows]


@router.put("/{tenant_id}/catalog")
def save_product(tenant_id: TenantId, user_id: SellerUser, product: ProductEdit):
    offer = product.offer
    with seller_session(tenant_id, user_id, "catalog.write", write=True, allocate_sku=offer is not None) as session:
        product_id = ProductBatchRepository(session, tenant_id).upsert(
            product.external_id, None, {"title": product.title, "updated_at": datetime.now(timezone.utc)},
        )
        if offer is not None:
            repository = OfferBatchRepository(session, tenant_id, "seller:catalog")
            try:
                offer_id = repository.upsert_offer(OfferModel(product_id=product_id, sku=offer.sku))
            except hosting.HostingSkuLimitReached as exc:
                raise seller_error(409, "hosting_sku_limit_reached") from exc
            repository.upsert_price(PriceModel(offer_id=offer_id, price_type="regular", amount=offer.price, currency="RUB"))
            repository.upsert_stock(StockModel(offer_id=offer_id, warehouse_id=WAREHOUSE, qty=offer.stock))
    return product.model_dump(mode="json", exclude_none=True)


@router.get("/{tenant_id}/orders")
def orders(tenant_id: TenantId, user_id: SellerUser, limit: Page = 50, offset: Offset = 0):
    with seller_session(tenant_id, user_id, "orders.read") as session:
        rows = session.execute(text("""
            SELECT o.id, o.status, o.total, o.channel, o.created_at, d.shipping
            FROM orders AS o
            LEFT JOIN order_deliveries AS d ON d.tenant_id = o.tenant_id AND d.order_id = o.id
            WHERE o.tenant_id = :tenant
            ORDER BY o.created_at DESC, o.id DESC LIMIT :limit OFFSET :offset
        """), {"tenant": tenant_id, "limit": limit, "offset": offset}).mappings().all()
        return [dict(row) for row in rows]


class FulfillmentUpdate(BaseModel):
    status: Literal["packed", "shipped", "delivered"]


FULFILLMENT_PREDECESSOR = {"packed": "paid", "shipped": "packed", "delivered": "shipped"}


@router.patch("/{tenant_id}/orders/{order_id}/fulfillment")
def update_fulfillment(tenant_id: TenantId, order_id: str, user_id: SellerUser, change: FulfillmentUpdate):
    params = {"tenant": tenant_id, "id": order_id}
    with seller_session(tenant_id, user_id, "orders.write", write=True) as session:
        current = session.scalar(text("""
            SELECT status FROM orders WHERE tenant_id = :tenant AND id = :id FOR UPDATE
        """), params)
        if current is None:
            raise seller_error(404, "seller_order_not_found")
        if current == change.status:
            return change
        if current != FULFILLMENT_PREDECESSOR[change.status]:
            raise seller_error(409, "seller_fulfillment_transition_conflict")
        session.execute(text("""
            UPDATE orders SET status = :status, updated_at = clock_timestamp()
            WHERE tenant_id = :tenant AND id = :id
        """), {**params, "status": change.status})
        return change


@router.get("/{tenant_id}/orders/export")
def export_orders(tenant_id: TenantId, user_id: SellerUser, limit: Page = 100, offset: Offset = 0):
    with seller_session(tenant_id, user_id, "data.export") as session:
        rows = session.execute(text("""
            SELECT id, status, total, channel, created_at, updated_at
            FROM orders WHERE tenant_id = :tenant
            ORDER BY created_at DESC, id DESC LIMIT :limit OFFSET :offset
        """), {"tenant": tenant_id, "limit": limit + 1, "offset": offset}).mappings().all()
        return {
            "orders": [dict(row) for row in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None,
        }


@router.get("/{tenant_id}/domains")
def domains(tenant_id: TenantId, user_id: SellerUser):
    with seller_session(tenant_id, user_id, "domains.manage"):
        return sorted(domain for domain, shop in verified_domains().items() if shop == tenant_id)


@router.get("/{tenant_id}/hosting")
def hosting_summary(tenant_id: TenantId, user_id: SellerUser):
    now = datetime.now(timezone.utc)
    with seller_session(tenant_id, user_id, "billing.manage") as session:
        plan, active_period = hosting.hosting_plan(session, tenant_id, now)
        orders_count, agent_orders_count = hosting.order_usage(session, tenant_id, *hosting.utc_month(now))
        return {
            "plan": plan,
            "orders_count": orders_count,
            "agent_orders_count": agent_orders_count,
            "orders_limit": hosting.ORDER_LIMITS[plan],
            "sku_count": hosting.sku_usage(session, tenant_id),
            "sku_limit": hosting.SKU_LIMITS[plan],
            "period_end": active_period["period_end"] if active_period else None,
        }


@router.post("/{tenant_id}/payment-profile/check")
def check_payment_profile(tenant_id: TenantId, user_id: SellerUser):
    with seller_session(tenant_id, user_id, "integrations.manage"):
        try:
            profile = resolve_checkout_payment(tenant_id, currency="RUB")
        except ValueError as exc:
            raise seller_error(409, "seller_test_payment_profile_unavailable") from exc
        return {"provider": profile.provider}
