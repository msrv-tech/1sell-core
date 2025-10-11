from __future__ import annotations

import uuid
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import MetaData, Table, insert, update

from ..db import session_scope


_SHOW_INTERNAL = os.getenv("DOCS_INTERNAL", "0") == "1"
router = APIRouter(prefix="/internal/payments_emulator", include_in_schema=_SHOW_INTERNAL, tags=["internal"])


class CreatePaymentRequest(BaseModel):
    order_id: str
    amount: float | None = None


@router.post("/create")
def create_payment(req: CreatePaymentRequest):
    pid = f"pm_{uuid.uuid4().hex[:10]}"
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_payments = Table("payments", md, autoload_with=s.bind)
        # проверим, что заказ существует
        if not s.execute(t_orders.select().where(t_orders.c.id == req.order_id)).first():
            raise HTTPException(status_code=404, detail="order_not_found")
        s.execute(insert(t_payments).values(id=pid, order_id=req.order_id, status="pending", amount=req.amount))
        s.commit()
    return {"payment_id": pid, "status": "pending"}


class CallbackRequest(BaseModel):
    payment_id: str
    status: str  # paid|failed


@router.post("/callback")
def payment_callback(req: CallbackRequest):
    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)
        t_orders = Table("orders", md, autoload_with=s.bind)
        row = s.execute(t_payments.select().where(t_payments.c.id == req.payment_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="payment_not_found")
        s.execute(update(t_payments).where(t_payments.c.id == req.payment_id).values(status=req.status))
        # обновляем статус заказа, если оплачен
        if req.status == "paid":
            s.execute(update(t_orders).where(t_orders.c.id == row["order_id"]).values(status="paid"))
        s.commit()
    return {"ok": True}


