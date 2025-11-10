from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import MetaData, Table

from ..db import session_scope


router = APIRouter(tags=["payments"])  # публичные ручки для фронта


class PaymentStatusResponse(BaseModel):
    payment_id: str
    order_id: str
    status: str
    amount: float | None
    payment_method: str | None
    description: str | None
    created_at: str
    updated_at: str
    failure_reason: str | None
    external_transaction_id: str | None
    payment_url: str | None = None


class OrderPaymentInfo(BaseModel):
    order_id: str
    payment_id: str | None
    payment_status: str | None
    payment_amount: float | None
    payment_url: str | None


@router.get(
    "/payments/{payment_id}/status",
    response_model=PaymentStatusResponse,
    summary="Get payment status / Статус платежа",
    description=(
        "English: Returns detailed payment status by id.\n\n"
        "Русский: Возвращает детальный статус платежа по идентификатору."
    ),
    responses={200: {"description": "OK"}, 404: {"description": "Not found"}},
)
def get_payment_status(payment_id: str) -> PaymentStatusResponse:
    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)
        row = (
            s.execute(t_payments.select().where(t_payments.c.id == payment_id))
            .mappings()
            .first()
        )
        if not row:
            raise HTTPException(
                status_code=404,
                detail={"code": "payment_not_found", "message": "Payment not found"},
            )

        return PaymentStatusResponse(
            payment_id=row["id"],
            order_id=row["order_id"],
            status=row["status"],
            amount=float(row["amount"]) if row["amount"] else None,
            payment_method=row.get("payment_method"),
            description=row.get("description"),
            created_at=row["created_at"].isoformat(),
            updated_at=row["updated_at"].isoformat()
            if row.get("updated_at")
            else row["created_at"].isoformat(),
            failure_reason=row.get("failure_reason"),
            external_transaction_id=row.get("external_transaction_id"),
             currency=row.get("currency"),
             provider=row.get("provider"),
            payment_url=f"/payments/{payment_id}/pay"
            if row["status"] in {"pending", "requires_action"}
            else None,
        )


@router.get(
    "/orders/{order_id}/payment",
    response_model=OrderPaymentInfo,
    summary="Get order payment info / Информация о платеже заказа",
    description=(
        "English: Returns payment information for an order.\n\n"
        "Русский: Возвращает информацию о платеже для заказа."
    ),
    responses={200: {"description": "OK"}, 404: {"description": "Not found"}},
)
def get_order_payment_info(order_id: str) -> OrderPaymentInfo:
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        # Проверяем существование заказа
        order_row = (
            s.execute(t_orders.select().where(t_orders.c.id == order_id))
            .mappings()
            .first()
        )
        if not order_row:
            raise HTTPException(
                status_code=404,
                detail={"code": "order_not_found", "message": "Order not found"},
            )

        # Ищем последний платёж для заказа
        payment_row = (
            s.execute(
                t_payments.select()
                .where(t_payments.c.order_id == order_id)
                .order_by(t_payments.c.created_at.desc())
                .limit(1)
            )
            .mappings()
            .first()
        )

        if payment_row:
            return OrderPaymentInfo(
                order_id=order_id,
                payment_id=payment_row["id"],
                payment_status=payment_row["status"],
                payment_amount=float(payment_row["amount"])
                if payment_row["amount"]
                else None,
                payment_url=f"/payments/{payment_row['id']}/pay"
                if payment_row["status"] in {"pending", "requires_action"}
                else None,
            )
        else:
            return OrderPaymentInfo(
                order_id=order_id,
                payment_id=None,
                payment_status=None,
                payment_amount=None,
                payment_url=None,
            )


@router.get(
    "/payments",
    summary="List payments / Список платежей",
    description=(
        "English: Returns a paginated list of payments with optional filtering.\n\n"
        "Русский: Возвращает постраничный список платежей с опциональной фильтрацией."
    ),
    responses={200: {"description": "OK"}},
)
def list_payments(
    order_id: Optional[str] = Query(default=None, description="Filter by order ID"),
    status: Optional[str] = Query(default=None, description="Filter by payment status"),
    limit: int = Query(
        default=50, ge=1, le=100, description="Number of payments to return"
    ),
    offset: int = Query(default=0, ge=0, description="Number of payments to skip"),
):
    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)

        query = t_payments.select()

        if order_id:
            query = query.where(t_payments.c.order_id == order_id)
        if status:
            query = query.where(t_payments.c.status == status)

        query = (
            query.order_by(t_payments.c.created_at.desc()).offset(offset).limit(limit)
        )

        rows = s.execute(query).mappings().all()

        payments = []
        for row in rows:
            payments.append(
                {
                    "payment_id": row["id"],
                    "order_id": row["order_id"],
                    "status": row["status"],
                    "amount": float(row["amount"]) if row["amount"] else None,
                    "created_at": row["created_at"].isoformat(),
                    "updated_at": row["updated_at"].isoformat()
                    if row.get("updated_at")
                    else row["created_at"].isoformat(),
                    "failure_reason": row.get("failure_reason"),
                    "external_transaction_id": row.get("external_transaction_id"),
                    "currency": row.get("currency"),
                    "provider": row.get("provider"),
                }
            )

        return {
            "payments": payments,
            "total": len(payments),
            "limit": limit,
            "offset": offset,
        }
