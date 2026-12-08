from __future__ import annotations

import os
from decimal import Decimal
from fastapi import APIRouter, Header, HTTPException, Path, Response, Request
from pydantic import BaseModel, Field, conint, constr
from typing import List, Optional, Tuple
from uuid import uuid4
from sqlalchemy import MetaData, Table, select, func, update, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from src.core.db import session_scope
from src.core.mw.tenant import get_tenant_id, integration_access_mode
from src.core.repositories.coupons import CouponsRepository
from src.core.repositories.idempotency import IdempotencyRepository
from src.core.services.coupons import (
    CouponService,
    CouponNotFoundError,
    CouponInactiveError,
    CouponExpiredError,
    CouponNotYetValidError,
    CouponUsageLimitReachedError,
    CouponMinOrderAmountError,
    CouponValidationError,
)
from .orders_create import _storefront_user


router = APIRouter(tags=["Cart"], responses={401: {"description": "Unauthorized"}, 403: {"description": "Forbidden"}})


def _find_or_create_cart(
    s: Session,
    request: Request,
    response: Response,
    cart_id: Optional[str] = None,
    x_user_id: Optional[str] = None,
    create_if_not_found: bool = True,
) -> Tuple[dict, Optional[str]]:
    """Находит или создает корзину. Возвращает (cart_row, guest_token)"""
    md = MetaData()
    t_carts = Table("carts", md, autoload_with=s.bind)
    tenant_id = func.current_setting("app.tenant_id", True)
    tenant_carts = select(t_carts).where(t_carts.c.tenant_id == tenant_id)
    guest_token: Optional[str] = request.cookies.get("guest_token")
    cart_row = None

    if integration_access_mode() == "saas":
        x_user_id = _storefront_user(s, request)
        if x_user_id:
            tenant_carts = tenant_carts.where(t_carts.c.user_id == x_user_id)
        elif guest_token:
            tenant_carts = tenant_carts.where(t_carts.c.user_id.is_(None), t_carts.c.guest_token == guest_token)
        elif cart_id:
            raise HTTPException(status_code=404, detail={"code": "cart_not_found", "message": "cart not found"})

    # Если передан cart_id - ищем по нему
    if cart_id:
        cart_row = s.execute(
            tenant_carts.where(t_carts.c.id == cart_id).limit(1)
        ).mappings().first()
        if not cart_row and not create_if_not_found:
            raise HTTPException(status_code=404, detail={"code": "cart_not_found", "message": "cart not found"})
        
        # Если корзина найдена и это корзина гостя, обновляем guest_token
        if cart_row and cart_row["guest_token"] and not x_user_id:
            guest_token = cart_row["guest_token"]
            # Устанавливаем cookie с правильным guest_token
            secure_cookie = os.getenv("ENVIRONMENT", "development") == "production" or request.url.scheme == "https"
            response.set_cookie(
                key="guest_token",
                value=guest_token,
                httponly=True,
                samesite="lax",
                secure=secure_cookie,
            )
    else:
        # Старая логика по user_id или guest_token
        if x_user_id:
            cart_row = s.execute(
                tenant_carts.where(t_carts.c.user_id == x_user_id).limit(1)
            ).mappings().first()
        if not x_user_id and guest_token:
            cart_row = s.execute(
                tenant_carts.where(t_carts.c.guest_token == guest_token).limit(1)
            ).mappings().first()

        # Создаём корзину при отсутствии (только если разрешено)
        if not cart_row and create_if_not_found:
            new_id = f"cart-{uuid4().hex}"
            # Если это корзина гостя, создаем новый guest_token
            if not x_user_id and not guest_token:
                guest_token = uuid4().hex
                # Устанавливаем cookie только при создании новой корзины
                secure_cookie = os.getenv("ENVIRONMENT", "development") == "production" or request.url.scheme == "https"
                response.set_cookie(
                    key="guest_token",
                    value=guest_token,
                    httponly=True,
                    samesite="lax",
                    secure=secure_cookie,
                )
            
            insert_values = {
                "id": new_id,
                "tenant_id": tenant_id,
                "user_id": x_user_id,
                "guest_token": None if x_user_id else guest_token,
            }
            s.execute(t_carts.insert().values(**insert_values))
            cart_row = s.execute(tenant_carts.where(t_carts.c.id == new_id)).mappings().first()

    if not cart_row:
        raise HTTPException(status_code=404, detail={"code": "cart_not_found", "message": "cart not found"})
    
    return dict(cart_row), guest_token


class CartItem(BaseModel):
    offer_id: constr(min_length=1, max_length=128)
    qty: int
    price: Optional[float] = Field(default=None, description="Snapshot price at the time of adding")


class Cart(BaseModel):
    id: str
    items: List[CartItem]
    total: float
    discount: Optional[float] = Field(default=None, description="Discount amount")
    applied_coupon: Optional[str] = Field(default=None, description="Applied coupon code")


class AddItemRequest(BaseModel):
    offer_id: constr(min_length=1, max_length=128)
    qty: int


class UpdateItemRequest(BaseModel):
    qty: conint(ge=0)


class ApplyCouponRequest(BaseModel):
    code: constr(min_length=1, max_length=64)


@router.get(
    "/cart",
    summary="Get current cart / Получить текущую корзину",
    description=(
        "English: Returns current cart for user or guest (by cookie) or by cart_id.\n\n"
        "Русский: Возвращает текущую корзину пользователя или гостя (по cookie) или по cart_id."
    ),
    responses={
        200: {"description": "Cart returned", "model": Cart},
        400: {"description": "Bad request"},
        404: {"description": "Cart not found"},
        429: {"description": "Too Many Requests"},
    },
)
def get_cart(
    request: Request,
    response: Response,
    cart_id: Optional[str] = None,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> Cart:
    with session_scope() as s:
        # Находим или создаем корзину
        cart_row, guest_token = _find_or_create_cart(
            s, request, response, cart_id, x_user_id, create_if_not_found=True
        )
        
        md = MetaData()
        t_items = Table("cart_items", md, autoload_with=s.bind)

        # Загружаем позиции
        items = [
            CartItem(
                offer_id=row["offer_id"],
                qty=row["qty"],
                price=float(row["price_snapshot"]) if row["price_snapshot"] is not None else None,
            )
            for row in s.execute(select(t_items).where(t_items.c.cart_id == cart_row["id"]).order_by(t_items.c.offer_id)).mappings().all()
        ]
        total = sum((it.price or 0.0) * it.qty for it in items)
        try:
            response.headers["ETag"] = f'W/"{int(cart_row["version"]) }"'
        except Exception:
            pass
        return Cart(id=cart_row["id"], items=items, total=round(total, 2), discount=None, applied_coupon=None)


@router.post(
    "/cart/items",
    status_code=201,
    summary="Add or update item / Добавить или обновить позицию",
    description=(
        "English: Adds item to cart or updates qty if exists (idempotent by offer_id).\n\n"
        "Русский: Добавляет позицию в корзину или обновляет количество, если уже есть (идемпотентно по offer_id)."
    ),
    responses={
        201: {"description": "Item added/updated", "model": Cart},
        400: {"description": "Bad request"},
        409: {"description": "Conflict"},
        422: {"description": "Validation error"},
        429: {"description": "Too Many Requests"},
    },
)
def add_item(
    request: Request,
    response: Response,
    body: AddItemRequest,
    cart_id: Optional[str] = None,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
    x_idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
) -> Cart:
    md = MetaData()
    with session_scope() as s:
        # валидация количества
        if body.qty < 1:
            raise HTTPException(
                status_code=400,
                detail={"code": "invalid_quantity", "message": "qty must be >= 1"},
            )

        t_offers = Table("offers", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        offer_query = (
            select(t_offers.c.id)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .where(t_offers.c.id == body.offer_id, t_products.c.tenant_id == get_tenant_id())
        )
        if s.scalar(offer_query) is None:
            raise HTTPException(status_code=422, detail={"code": "offer_not_found", "message": "offer_id not found"})

        cart_row = None
        if integration_access_mode() == "saas":
            cart_row, _ = _find_or_create_cart(
                s, request, response, cart_id, x_user_id, create_if_not_found=True
            )
            cart_id = cart_row["id"]
            x_user_id = cart_row["user_id"]

        # Проверяем idempotency, если передан ключ
        if x_idempotency_key:
            idempotency = IdempotencyRepository(s)
            request_data = {
                "offer_id": body.offer_id,
                "qty": body.qty,
                "cart_id": cart_id,
                "user_id": x_user_id,
            }
            if get_tenant_id() != "default":
                request_data["tenant_id"] = get_tenant_id()
            
            # Проверяем, есть ли уже такой запрос
            existing = idempotency.get_valid(
                x_idempotency_key, 
                "POST /cart/items", 
                x_user_id, 
                request_data
            )
            
            if existing:
                # Возвращаем сохраненный ответ
                response.status_code = existing["status_code"]
                return Cart(**existing["response_data"])
        
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)

        if cart_row is None:
            cart_row, _ = _find_or_create_cart(
                s, request, response, cart_id, x_user_id, create_if_not_found=True
            )
        cart_id = cart_row["id"]

        # determine price snapshot and validate presence
        price_row = s.execute(
            select(t_prices.c.amount).where(t_prices.c.offer_id == body.offer_id).limit(1)
        ).first()
        if not price_row:
            raise HTTPException(status_code=422, detail={"code": "price_not_found", "message": "price not found for offer"})
        price_snapshot = price_row[0]

        # validate stock availability
        total_stock = s.execute(
            select(func.coalesce(func.sum(t_stocks.c.qty), 0)).where(t_stocks.c.offer_id == body.offer_id)
        ).scalar() or 0
        if body.qty > int(total_stock):
            raise HTTPException(status_code=422, detail={"code": "insufficient_stock", "message": "not enough stock"})

        # upsert item by (cart_id, offer_id)
        stmt = (
            pg_insert(t_items)
            .values(
                cart_id=cart_id,
                offer_id=body.offer_id,
                qty=body.qty,
                price_snapshot=price_snapshot,
                tenant_id=func.current_setting("app.tenant_id", True),
            )
            .on_conflict_do_update(
                index_elements=[t_items.c.cart_id, t_items.c.offer_id],
                set_={"qty": body.qty}
            )
        )
        s.execute(stmt)

        # bump version
        s.execute(
            update(t_carts)
            .where(t_carts.c.id == cart_id)
            .values(version=t_carts.c.version + 1, updated_at=func.now())
        )

        # return updated cart
        items = [
            CartItem(
                offer_id=row["offer_id"],
                qty=row["qty"],
                price=float(row["price_snapshot"]) if row["price_snapshot"] is not None else None,
            )
            for row in s.execute(select(t_items).where(t_items.c.cart_id == cart_id).order_by(t_items.c.offer_id)).mappings().all()
        ]
        total = sum((it.price or 0.0) * it.qty for it in items)
        new_version = s.execute(select(t_carts.c.version).where(t_carts.c.id == cart_id)).scalar()
        try:
            response.headers["ETag"] = f'W/"{int(new_version)}"'
        except Exception:
            pass
        
        cart_result = Cart(id=cart_id, items=items, total=round(total, 2), discount=None, applied_coupon=None)
        
        # Сохраняем результат в idempotency, если передан ключ
        if x_idempotency_key:
            idempotency = IdempotencyRepository(s)
            idempotency.create(
                x_idempotency_key,
                "POST /cart/items",
                x_user_id,
                request_data,
                cart_result.model_dump(),
                201  # status code
            )
        
        return cart_result


@router.patch(
    "/cart/items/{offer_id}",
    summary="Update item qty / Обновить количество позиции",
    description=(
        "English: Updates qty for specific offer. Uses ETag/If-Match for concurrency.\n\n"
        "Русский: Обновляет количество для оффера. Использует ETag/If-Match для конкуренции."
    ),
    responses={
        200: {"description": "Item updated", "model": Cart},
        400: {"description": "Bad request"},
        404: {"description": "Not found"},
        409: {"description": "ETag mismatch"},
        422: {"description": "Validation error"},
        429: {"description": "Too Many Requests"},
    },
)
def update_item(
    request: Request,
    response: Response,
    offer_id: str = Path(..., min_length=1, max_length=128),
    body: UpdateItemRequest = ...,  # noqa: B008
    cart_id: Optional[str] = None,
    if_match: Optional[str] = Header(default=None, alias="If-Match"),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> Cart:
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)

        # Находим корзину
        cart_row, guest_token = _find_or_create_cart(
            s, request, response, cart_id, x_user_id, create_if_not_found=False
        )

        current_version = int(cart_row["version"]) if cart_row.get("version") is not None else 0
        if if_match is not None:
            token = if_match.strip()
            token = token.removeprefix("W/").strip().strip('"')
            try:
                expected = int(token)
            except Exception:
                raise HTTPException(status_code=409, detail={"code": "etag_mismatch", "message": "invalid_if_match"})
            if expected != current_version:
                raise HTTPException(status_code=409, detail={"code": "etag_mismatch", "message": "version conflict"})

        if body.qty == 0:
            result = s.execute(
                delete(t_items).where(t_items.c.cart_id == cart_row["id"], t_items.c.offer_id == offer_id)
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail={"code": "not_found", "message": "item not found"})
        else:
            found = s.execute(
                select(func.count()).select_from(t_items).where(t_items.c.cart_id == cart_row["id"], t_items.c.offer_id == offer_id)
            ).scalar()
            if not found:
                raise HTTPException(status_code=404, detail={"code": "not_found", "message": "item not found"})
            # validate stock availability for new qty
            total_stock = s.execute(
                select(func.coalesce(func.sum(t_stocks.c.qty), 0)).where(t_stocks.c.offer_id == offer_id)
            ).scalar() or 0
            if body.qty > int(total_stock):
                raise HTTPException(status_code=422, detail={"code": "insufficient_stock", "message": "not enough stock"})
            s.execute(
                update(t_items).where(t_items.c.cart_id == cart_row["id"], t_items.c.offer_id == offer_id).values(qty=body.qty)
            )

        s.execute(
            update(t_carts)
            .where(t_carts.c.id == cart_row["id"])
            .values(version=t_carts.c.version + 1, updated_at=func.now())
        )

        items = [
            CartItem(
                offer_id=row["offer_id"],
                qty=row["qty"],
                price=float(row["price_snapshot"]) if row["price_snapshot"] is not None else None,
            )
            for row in s.execute(select(t_items).where(t_items.c.cart_id == cart_row["id"]).order_by(t_items.c.offer_id)).mappings().all()
        ]
        total = sum((it.price or 0.0) * it.qty for it in items)
        new_version = s.execute(select(t_carts.c.version).where(t_carts.c.id == cart_row["id"]).limit(1)).scalar()
        try:
            response.headers["ETag"] = f'W/"{int(new_version)}"'
        except Exception:
            pass
        return Cart(id=cart_row["id"], items=items, total=round(total, 2), discount=None, applied_coupon=None)


@router.delete(
    "/cart/items/{offer_id}",
    status_code=204,
    summary="Remove item / Удалить позицию",
    description=(
        "English: Removes specific offer from cart.\n\n"
        "Русский: Удаляет указанную позицию из корзины."
    ),
    responses={
        204: {"description": "Item removed"},
        404: {"description": "Not found"},
        429: {"description": "Too Many Requests"},
    },
)
def remove_item(
    request: Request,
    response: Response,
    offer_id: str = Path(..., min_length=1, max_length=128),
    cart_id: Optional[str] = None,
    if_match: Optional[str] = Header(default=None, alias="If-Match"),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> None:
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)

        # Находим корзину
        cart_row, guest_token = _find_or_create_cart(
            s, request, response, cart_id, x_user_id, create_if_not_found=False
        )

        if if_match is not None:
            current_version = int(cart_row["version"]) if cart_row.get("version") is not None else 0
            token = if_match.strip().removeprefix("W/").strip().strip('"')
            try:
                expected = int(token)
            except Exception:
                raise HTTPException(status_code=409, detail={"code": "etag_mismatch", "message": "invalid_if_match"})
            if expected != current_version:
                raise HTTPException(status_code=409, detail={"code": "etag_mismatch", "message": "version conflict"})

        result = s.execute(
            delete(t_items).where(t_items.c.cart_id == cart_row["id"], t_items.c.offer_id == offer_id)
        )
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail={"code": "not_found", "message": "item not found"})

        s.execute(
            update(t_carts)
            .where(t_carts.c.id == cart_row["id"])
            .values(version=t_carts.c.version + 1, updated_at=func.now())
        )
        new_version = s.execute(select(t_carts.c.version).where(t_carts.c.id == cart_row["id"]).limit(1)).scalar()
        try:
            response.headers["ETag"] = f'W/"{int(new_version)}"'
        except Exception:
            pass
        return None


@router.post(
    "/cart/apply-coupon",
    summary="Apply coupon / Применить купон",
    description=(
        "English: Applies a coupon to the current cart and recalculates totals.\n\n"
        "Русский: Применяет купон к текущей корзине и пересчитывает сумму."
    ),
    responses={
        200: {"description": "Coupon applied", "model": Cart},
        400: {"description": "Bad request"},
        404: {"description": "Coupon not found"},
        422: {"description": "Coupon invalid/expired/conditions not met"},
        429: {"description": "Too Many Requests"},
    },
)
def apply_coupon(
    body: ApplyCouponRequest,
    request: Request,
    response: Response,
    cart_id: Optional[str] = None,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> Cart:
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)

        # Находим корзину
        cart_row, guest_token = _find_or_create_cart(
            s, request, response, cart_id, x_user_id, create_if_not_found=False
        )

        # Рассчитываем сумму
        items = [
            CartItem(
                offer_id=row["offer_id"],
                qty=row["qty"],
                price=float(row["price_snapshot"]) if row["price_snapshot"] is not None else 0.0,
            )
            for row in s.execute(select(t_items).where(t_items.c.cart_id == cart_row["id"]).order_by(t_items.c.offer_id)).mappings().all()
        ]
        subtotal = sum((it.price or 0.0) * it.qty for it in items)

        # Используем CouponService для валидации и применения купона
        coupon_repo = CouponsRepository(s)
        coupon_service = CouponService(coupon_repo)
        
        try:
            coupon, discount_decimal = coupon_service.apply_coupon(
                body.code,
                Decimal(str(subtotal))
            )
            discount = float(discount_decimal)
            
            # Метрика успешного применения
            from .health import inc_coupon_apply
            try:
                inc_coupon_apply()
            except Exception:
                pass
                
        except CouponNotFoundError as e:
            from .health import inc_coupon_error
            try:
                inc_coupon_error()
            except Exception:
                pass
            raise HTTPException(
                status_code=404,
                detail={"code": e.code, "message": e.message}
            )
        except (
            CouponInactiveError,
            CouponExpiredError,
            CouponNotYetValidError,
            CouponUsageLimitReachedError,
            CouponMinOrderAmountError,
        ) as e:
            from .health import inc_coupon_error
            try:
                inc_coupon_error()
            except Exception:
                pass
            raise HTTPException(
                status_code=422,
                detail={"code": e.code, "message": e.message}
            )
        except CouponValidationError as e:
            from .health import inc_coupon_error
            try:
                inc_coupon_error()
            except Exception:
                pass
            raise HTTPException(
                status_code=400,
                detail={"code": e.code, "message": e.message}
            )

        new_total = max(0.0, round(subtotal - discount, 2))

        # bump version корзины
        s.execute(update(t_carts).where(t_carts.c.id == cart_row["id"]).values(version=t_carts.c.version + 1, updated_at=func.now()))
        new_version = s.execute(select(t_carts.c.version).where(t_carts.c.id == cart_row["id"]).limit(1)).scalar()
        try:
            response.headers["ETag"] = f'W/"{int(new_version)}"'
        except Exception:
            pass

        return Cart(
            id=cart_row["id"],
            items=items,
            total=new_total,
            discount=discount,
            applied_coupon=body.code
        )


