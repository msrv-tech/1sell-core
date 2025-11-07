from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Header, Request, Response  # type: ignore[import]
from pydantic import BaseModel, Field  # type: ignore[import]
from sqlalchemy import MetaData, Table, insert, select  # type: ignore[import]

from ..db import session_scope
from ..repositories.idempotency import IdempotencyRepository
from ..repositories.user_addresses import UserAddressesRepository
from ..mw.tenant import get_tenant_id


class OrderItemIn(BaseModel):
    offer_id: str = Field(min_length=1, max_length=64)
    qty: float = Field(gt=0, le=999999)
    price: float | None = Field(None, ge=0)


class OrderIn(BaseModel):
    id: str | None = Field(None, min_length=1, max_length=64)
    status: str = Field(default="new", min_length=1, max_length=32)
    channel: str | None = Field(None, max_length=32)
    total: float | None = Field(None, ge=0)
    items: List[OrderItemIn] = Field(min_length=1, max_length=100)
    # Дополнительные поля для гостевых заказов
    guest_email: str | None = Field(None, max_length=255)
    guest_phone: str | None = Field(None, max_length=20)
    shipping_address_id: int | None = Field(default=None, ge=1)


class OrderOut(BaseModel):
    id: str
    status: str
    channel: str | None
    total: float | None
    user_id: str | None
    guest_email: str | None
    guest_phone: str | None
    shipping_address_id: int | None
    created_at: str
    items: List[Dict[str, Any]]


router = APIRouter(tags=["orders"])  # security добавляется middleware-ом


def _validate_offers_and_prices(session, items: List[OrderItemIn]) -> Dict[str, Any]:
    """Валидирует существование офферов и получает актуальные цены"""
    md = MetaData()
    t_offers = Table("offers", md, autoload_with=session.bind)
    t_prices = Table("prices", md, autoload_with=session.bind)
    t_stocks = Table("stocks", md, autoload_with=session.bind)

    offer_ids = [item.offer_id for item in items]

    # Проверяем существование офферов
    offers_query = select(t_offers).where(t_offers.c.id.in_(offer_ids))
    existing_offers = {
        row.id: row for row in session.execute(offers_query).mappings().all()
    }

    missing_offers = [
        offer_id for offer_id in offer_ids if offer_id not in existing_offers
    ]
    if missing_offers:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_offers",
                "message": f"Offers not found: {', '.join(missing_offers)}",
            },
        )

    # Получаем актуальные цены
    prices_query = (
        select(t_prices)
        .where(t_prices.c.offer_id.in_(offer_ids))
        .where(t_prices.c.price_type == "regular")
    )
    prices = {
        row.offer_id: row for row in session.execute(prices_query).mappings().all()
    }

    # Получаем остатки
    stocks_query = (
        select(t_stocks)
        .where(t_stocks.c.offer_id.in_(offer_ids))
        .where(t_stocks.c.warehouse_id == "main")  # Основной склад
    )
    stocks = {
        row.offer_id: row for row in session.execute(stocks_query).mappings().all()
    }

    validated_items = []
    total_amount = 0.0

    for item in items:
        offer_id = item.offer_id
        price_data = prices.get(offer_id)
        stock_data = stocks.get(offer_id)

        # Используем переданную цену или актуальную из БД
        item_price = item.price
        if item_price is None:
            if price_data:
                item_price = float(price_data.amount)
            else:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "no_price",
                        "message": f"No price found for offer {offer_id}",
                    },
                )

        # Проверяем остатки
        available_qty = float(stock_data.qty) if stock_data else 0.0
        if item.qty > available_qty:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "insufficient_stock",
                    "message": f"Insufficient stock for offer {offer_id}: requested {item.qty}, available {available_qty}",
                },
            )

        item_total = item_price * item.qty
        total_amount += item_total

        validated_items.append(
            {
                "offer_id": offer_id,
                "qty": item.qty,
                "price": item_price,
                "total": item_total,
            }
        )

    return {"items": validated_items, "total": total_amount}


@router.post(
    "/orders",
    status_code=201,
    summary="Create order / Создать заказ",
    description=(
        "English: Creates a new order with items. Supports both guest and authenticated users. "
        "Validates offers, prices, and stock availability. Supports Idempotency-Key.\n\n"
        "Русский: Создаёт новый заказ с позициями. Поддерживает гостевых и авторизованных пользователей. "
        "Валидирует офферы, цены и наличие остатков. Поддерживает Idempotency-Key."
    ),
    responses={
        201: {
            "description": "Created",
            "content": {
                "application/json": {"examples": {"ok": {"value": {"id": "o1"}}}}
            },
        },
        409: {"description": "Conflict"},
        422: {"description": "Validation error"},
    },
)
def create_order(
    payload: OrderIn,
    request: Request,
    response: Response,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
) -> OrderOut:
    # Генерируем ID заказа, если не передан
    order_id = payload.id or f"order-{uuid.uuid4().hex[:12]}"

    md = MetaData()
    tenant_id = get_tenant_id()
    with session_scope() as s:
        # Проверяем idempotency, если передан ключ
        if x_idempotency_key:
            idempotency = IdempotencyRepository(s)
            request_data = {
                "order_id": order_id,
                "items": [item.model_dump() for item in payload.items],
                "user_id": x_user_id,
                "guest_email": payload.guest_email,
                "guest_phone": payload.guest_phone,
            }

            # Проверяем, есть ли уже такой запрос
            existing = idempotency.get_valid(
                x_idempotency_key, "POST /orders", x_user_id, request_data
            )

            if existing:
                # Возвращаем сохранённый ответ
                return OrderOut.model_validate(existing["response_data"])

        t_orders = Table("orders", md, autoload_with=s.bind)
        t_items = Table("order_items", md, autoload_with=s.bind)

        # Проверка существования заказа
        existing = s.execute(t_orders.select().where(t_orders.c.id == order_id)).first()
        if existing:
            raise HTTPException(status_code=409, detail="Order already exists")

        # Валидация офферов, цен и остатков
        validation_result = _validate_offers_and_prices(s, payload.items)

        # Используем валидированную сумму, если total не передан
        final_total = (
            payload.total if payload.total is not None else validation_result["total"]
        )

        # Определяем user_id для заказа
        order_user_id = x_user_id if x_user_id else None
        if payload.shipping_address_id is not None:
            if not x_user_id:
                raise HTTPException(status_code=400, detail="address_requires_user")
            try:
                user_id_int = int(x_user_id)
            except ValueError as exc:  # pragma: no cover
                raise HTTPException(status_code=400, detail="invalid_user_id") from exc

            addresses = UserAddressesRepository(s)
            address = addresses.get_for_user(payload.shipping_address_id, user_id_int, tenant_id)
            if not address:
                raise HTTPException(status_code=404, detail="address_not_found")
            addresses.touch_last_used(payload.shipping_address_id, user_id_int, tenant_id)

        # Получаем текущее время для created_at
        from datetime import datetime, timezone

        current_time = datetime.now(timezone.utc)

        # Создаём заказ
        s.execute(
            insert(t_orders).values(
                id=order_id,
                status=payload.status,
                channel=payload.channel or "web",
                total=final_total,
                user_id=order_user_id,
                guest_email=payload.guest_email,
                guest_phone=payload.guest_phone,
                created_at=current_time,
                updated_at=current_time,
            )
        )

        # Создаём позиции заказа
        for item_data in validation_result["items"]:
            s.execute(
                insert(t_items).values(
                    order_id=order_id,
                    offer_id=item_data["offer_id"],
                    qty=item_data["qty"],
                    price=item_data["price"],
                )
            )

        # Сохраняем результат для idempotency
        order_result = OrderOut(
            id=order_id,
            status=payload.status,
            channel=payload.channel or "web",
            total=final_total,
            user_id=order_user_id,
            guest_email=payload.guest_email,
            guest_phone=payload.guest_phone,
            shipping_address_id=payload.shipping_address_id,
            created_at=current_time.isoformat(),
            items=validation_result["items"],
        )

        if x_idempotency_key:
            idempotency.create(
                x_idempotency_key,
                "POST /orders",
                x_user_id,
                request_data,
                order_result.model_dump(),
                201,
            )

    return order_result
