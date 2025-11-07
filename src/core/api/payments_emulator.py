from __future__ import annotations

import uuid
import os
from typing import Optional
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import MetaData, Table, insert, update

from ..db import session_scope
from ..repositories.idempotency import IdempotencyRepository


_SHOW_INTERNAL = os.getenv("DOCS_INTERNAL", "0") == "1"
router = APIRouter(
    prefix="/internal/payments_emulator",
    include_in_schema=_SHOW_INTERNAL,
    tags=["internal"],
)


class CreatePaymentRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    amount: float | None = Field(None, ge=0)
    payment_method: str = Field(default="card", max_length=32)
    description: str | None = Field(None, max_length=255)


class PaymentResponse(BaseModel):
    payment_id: str
    status: str
    amount: float | None
    order_id: str
    created_at: str
    payment_url: str | None = None


class CallbackRequest(BaseModel):
    payment_id: str = Field(min_length=1, max_length=64)
    status: str = Field(max_length=32)
    failure_reason: str | None = Field(None, max_length=255)
    external_transaction_id: str | None = Field(None, max_length=128)


class PaymentStatusResponse(BaseModel):
    payment_id: str
    status: str
    amount: float | None
    order_id: str
    created_at: str
    updated_at: str
    failure_reason: str | None
    external_transaction_id: str | None


@router.post("/create", response_model=PaymentResponse)
def create_payment(
    req: CreatePaymentRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    """Создаёт новый платёж для заказа с поддержкой Idempotency-Key"""
    payment_id = f"pm_{uuid.uuid4().hex[:10]}"
    current_time = datetime.now(timezone.utc)

    with session_scope() as s:
        # Проверяем idempotency, если передан ключ
        if idempotency_key:
            idempotency = IdempotencyRepository(s)
            request_data = {
                "order_id": req.order_id,
                "amount": req.amount,
                "payment_method": req.payment_method,
                "description": req.description,
            }

            # Проверяем, есть ли уже такой запрос
            existing = idempotency.get_valid(
                idempotency_key,
                "POST /internal/payments_emulator/create",
                None,  # user_id не используется для внутренних API
                request_data,
            )

            if existing:
                # Возвращаем сохранённый ответ
                return PaymentResponse.model_validate(existing["response_data"])

        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)

        # Проверяем, что заказ существует
        order_row = (
            s.execute(t_orders.select().where(t_orders.c.id == req.order_id))
            .mappings()
            .first()
        )
        if not order_row:
            raise HTTPException(
                status_code=404,
                detail={"code": "order_not_found", "message": "Order not found"},
            )

        # Проверяем, что заказ не оплачен
        if order_row["status"] == "paid":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "order_already_paid",
                    "message": "Order is already paid",
                },
            )

        # Если сумма не указана, используем сумму заказа
        payment_amount = req.amount
        if payment_amount is None:
            payment_amount = float(order_row["total"]) if order_row["total"] else None

        if payment_amount is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "no_amount", "message": "Payment amount is required"},
            )

        # Создаём платёж
        s.execute(
            insert(t_payments).values(
                id=payment_id,
                order_id=req.order_id,
                status="pending",
                amount=payment_amount,
                payment_method=req.payment_method,
                description=req.description,
                created_at=current_time,
                updated_at=current_time,
            )
        )

        # Формируем ответ
        payment_response = PaymentResponse(
            payment_id=payment_id,
            status="pending",
            amount=payment_amount,
            order_id=req.order_id,
            created_at=current_time.isoformat(),
            payment_url=f"/payments/{payment_id}/pay",  # URL для оплаты
        )

        # Сохраняем результат для idempotency
        if idempotency_key:
            idempotency.create(
                idempotency_key,
                "POST /internal/payments_emulator/create",
                None,
                request_data,
                payment_response.model_dump(),
                200,
            )

    return payment_response


@router.post("/callback")
def payment_callback(req: CallbackRequest):
    """Обрабатывает callback от платёжной системы"""
    allowed_statuses = {"pending", "processing", "paid", "failed", "cancelled", "refunded"}
    if req.status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_status", "message": "Unsupported status"},
        )

    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)
        t_orders = Table("orders", md, autoload_with=s.bind)

        # Находим платёж
        payment_row = (
            s.execute(t_payments.select().where(t_payments.c.id == req.payment_id))
            .mappings()
            .first()
        )
        if not payment_row:
            raise HTTPException(
                status_code=404,
                detail={"code": "payment_not_found", "message": "Payment not found"},
            )

        current_time = datetime.now(timezone.utc)

        # Обновляем статус платежа
        update_data = {
            "status": req.status,
            "updated_at": current_time,
        }

        if req.failure_reason:
            update_data["failure_reason"] = req.failure_reason
        if req.external_transaction_id:
            update_data["external_transaction_id"] = req.external_transaction_id

        s.execute(
            update(t_payments)
            .where(t_payments.c.id == req.payment_id)
            .values(**update_data)
        )

        # Обновляем статус заказа в зависимости от статуса платежа
        if req.status == "paid":
            s.execute(
                update(t_orders)
                .where(t_orders.c.id == payment_row["order_id"])
                .values(status="paid", updated_at=current_time)
            )
        elif req.status in ["failed", "cancelled"]:
            s.execute(
                update(t_orders)
                .where(t_orders.c.id == payment_row["order_id"])
                .values(status="payment_failed", updated_at=current_time)
            )
        elif req.status == "refunded":
            s.execute(
                update(t_orders)
                .where(t_orders.c.id == payment_row["order_id"])
                .values(status="refunded", updated_at=current_time)
            )

    return {"ok": True}


@router.get("/status/{payment_id}", response_model=PaymentStatusResponse)
def get_payment_status(payment_id: str):
    """Получает статус платежа"""
    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)

        payment_row = (
            s.execute(t_payments.select().where(t_payments.c.id == payment_id))
            .mappings()
            .first()
        )
        if not payment_row:
            raise HTTPException(
                status_code=404,
                detail={"code": "payment_not_found", "message": "Payment not found"},
            )

        return PaymentStatusResponse(
            payment_id=payment_row["id"],
            status=payment_row["status"],
            amount=float(payment_row["amount"]) if payment_row["amount"] else None,
            order_id=payment_row["order_id"],
            created_at=payment_row["created_at"].isoformat(),
            updated_at=payment_row["updated_at"].isoformat(),
            failure_reason=payment_row.get("failure_reason"),
            external_transaction_id=payment_row.get("external_transaction_id"),
        )


@router.post("/simulate/{payment_id}")
def simulate_payment(payment_id: str, status: str = "paid"):
    """Симулирует изменение статуса платежа (для тестирования)"""
    if status not in [
        "pending",
        "processing",
        "paid",
        "failed",
        "cancelled",
        "refunded",
    ]:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_status", "message": "Invalid payment status"},
        )

    callback_req = CallbackRequest(
        payment_id=payment_id,
        status=status,
        failure_reason="Simulated failure" if status == "failed" else None,
        external_transaction_id=f"sim_{uuid.uuid4().hex[:8]}"
        if status == "paid"
        else None,
    )

    return payment_callback(callback_req)
