"""Tenant-scoped operations for the seller cabinet."""

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Query, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, text

from ..db import session_scope
from ..media_client import get_media_client
from ..media_config import media_config
from ..media_scope import lock_media_store, media_prefix, media_public_url
from ..mw.auth import SELLER_PREFIX
from ..mw.tenant import integration_access_mode, verified_domains
from ..payments.checkout_config import resolve_checkout_payment
from ..repositories.agent_stock import WAREHOUSE
from ..repositories.offer_batch import OfferBatchRepository
from ..repositories.products_batch import ProductBatchRepository
from ..services import hosting
from ..services.seller_memberships import lock_active_shop, require_membership, seller_error
from .offers_batch import OfferModel
from .prices_batch import PriceModel
from .sale_terms import SaleTermsRepository, ShopSaleSettings, Version
from .seller_memberships import SellerUser, TenantId
from .stocks_batch import StockModel

router = APIRouter(prefix=f"{SELLER_PREFIX}/shops", tags=["seller"])
Page = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
PRODUCT_PHOTO_LIMIT = 900 * 1024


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


def prepare_product_photo(file: UploadFile) -> bytes:
    limit = min(PRODUCT_PHOTO_LIMIT, media_config.max_file_size)
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise seller_error(413, "seller_product_photo_too_large")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 20_000_000 or getattr(source, "is_animated", False):
                raise ValueError("Unsupported photo dimensions or frames")
            photo = ImageOps.exif_transpose(source)
            photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            transparent = "A" in photo.getbands() or "transparency" in photo.info
            photo = photo.convert("RGBA" if transparent else "RGB")
            output = BytesIO()
            photo.save(output, format="WEBP", quality=85)
            return output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise seller_error(422, "seller_product_photo_invalid") from exc


@router.post("/{tenant_id}/catalog/photo")
def upload_product_photo(
    tenant_id: TenantId,
    user_id: SellerUser,
    external_id: Annotated[str, Form(min_length=1, max_length=128)],
    photo: Annotated[UploadFile, File()],
):
    with seller_session(tenant_id, user_id, "catalog.write", write=True) as session:
        products = ProductBatchRepository(session, tenant_id).products
        product = session.execute(select(products.c.id, products.c.images).where(
            products.c.tenant_id == tenant_id, products.c.external_id == external_id,
        ).with_for_update()).one_or_none()
        if product is None:
            raise seller_error(404, "seller_product_not_found")

        content = prepare_product_photo(photo)
        folder = media_prefix(tenant_id) + f"seller-products/{sha256(str(product.id).encode()).hexdigest()}/"
        key = folder + sha256(content).hexdigest() + ".webp"
        url_prefix = f"/media/{folder}" if integration_access_mode() == "saas" else media_public_url(folder, tenant_id)
        url = url_prefix + key.removeprefix(folder)
        images = product.images
        if isinstance(images, str):
            try:
                images = json.loads(images)
            except json.JSONDecodeError:
                images = None
        gallery = [url]
        if isinstance(images, list):
            gallery.extend(item for item in images if isinstance(item, str) and not item.startswith(url_prefix))

        lock_media_store(session, tenant_id)
        try:
            get_media_client().write_object(key, content, "image/webp", tenant_id=tenant_id)
        except OSError as exc:
            raise seller_error(503, "seller_product_photo_storage_unavailable") from exc
        if gallery != images:
            session.execute(products.update().where(
                products.c.tenant_id == tenant_id, products.c.id == product.id,
            ).values(images=gallery, updated_at=datetime.now(timezone.utc)))
    return {"url": url}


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


class SalePublication(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: Version | None
    settings: ShopSaleSettings


class SellerSaleTerms(BaseModel):
    version: str | None = None
    document_url: str | None = None
    settings: ShopSaleSettings | None = None


@router.get("/{tenant_id}/sale-terms", response_model=SellerSaleTerms)
def seller_sale_terms(tenant_id: TenantId, user_id: SellerUser):
    with seller_session(tenant_id, user_id, "sale.manage") as session:
        current = SaleTermsRepository(session, tenant_id).current(lock=False)
        return dict(current) if current else SellerSaleTerms()


@router.put("/{tenant_id}/sale-terms", response_model=SellerSaleTerms)
def publish_sale_terms(tenant_id: TenantId, user_id: SellerUser, publication: SalePublication):
    with session_scope(tenant_id=tenant_id) as session:
        repository = SaleTermsRepository(session, tenant_id)
        repository.lock_configuration(write=True)
        lock_active_shop(session, tenant_id)
        require_membership(session, tenant_id, user_id, "sale.manage")
        if integration_access_mode() != "saas":
            raise seller_error(409, "seller_sale_terms_require_saas")
        return dict(repository.publish(publication.settings, publication.expected_version))


class SellerHostingInvoice(BaseModel):
    external_number: str
    plan: hosting.HostingPlan
    amount_kopecks: str
    period_start: datetime
    period_end: datetime
    period_status: hosting.HostingPeriodStatus


class SellerHostingSummary(BaseModel):
    plan: hosting.HostingPlan
    orders_count: int
    agent_orders_count: int
    orders_limit: int | None
    sku_count: int
    sku_limit: int | None
    period_end: datetime | None
    invoices: list[SellerHostingInvoice]


@router.get("/{tenant_id}/hosting", response_model=SellerHostingSummary)
def hosting_summary(tenant_id: TenantId, user_id: SellerUser):
    now = datetime.now(timezone.utc)
    with seller_session(tenant_id, user_id, "billing.manage") as session:
        plan, active_period = hosting.hosting_plan(session, tenant_id, now)
        orders_count, agent_orders_count = hosting.order_usage(session, tenant_id, *hosting.utc_month(now))
        invoices = session.execute(text("""
            SELECT external_number, plan, CAST(amount_kopecks AS text) AS amount_kopecks,
                   period_start, period_end, paid_at
            FROM hosting_invoices
            WHERE tenant_id = :tenant
            ORDER BY period_start DESC, period_end DESC, external_number
            LIMIT 20
        """), {"tenant": tenant_id}).mappings()
        return {
            "plan": plan,
            "orders_count": orders_count,
            "agent_orders_count": agent_orders_count,
            "orders_limit": hosting.ORDER_LIMITS[plan],
            "sku_count": hosting.sku_usage(session, tenant_id),
            "sku_limit": hosting.SKU_LIMITS[plan],
            "period_end": active_period["period_end"] if active_period else None,
            "invoices": [{**row, "period_status": hosting.hosting_period_status(row, now)} for row in invoices],
        }


@router.post("/{tenant_id}/payment-profile/check")
def check_payment_profile(tenant_id: TenantId, user_id: SellerUser):
    with seller_session(tenant_id, user_id, "integrations.manage"):
        try:
            profile = resolve_checkout_payment(tenant_id, currency="RUB")
        except ValueError as exc:
            raise seller_error(409, "seller_test_payment_profile_unavailable") from exc
        return {"provider": profile.provider}
