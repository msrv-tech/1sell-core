from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from sqlalchemy import MetaData, Table

from ..db import session_scope


router = APIRouter(tags=["payments"])  # публичные ручки для фронта


@router.get(
    "/payments/{payment_id}/status",
    summary="Get payment status / Статус платежа",
    description=(
        "English: Returns payment status by id.\n\n"
        "Русский: Возвращает статус платежа по идентификатору."
    ),
    responses={200: {"description": "OK"}, 404: {"description": "Not found"}},
)
def get_payment_status(payment_id: str) -> dict:
    with session_scope() as s:
        md = MetaData()
        t_payments = Table("payments", md, autoload_with=s.bind)
        row = s.execute(t_payments.select().where(t_payments.c.id == payment_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="payment_not_found")
    return {
        "payment_id": row["id"],
        "order_id": row.get("order_id"),
        "status": row.get("status"),
        "amount": row.get("amount"),
    }


