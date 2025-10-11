from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import MetaData, Table, update

from ..db import session_scope


class OrderStatusUpdate(BaseModel):
    id: str
    status: str
    tracking: str | None = None


class BatchError(BaseModel):
    index: int
    code: str
    message: str
    details: Dict[str, Any] | None = None


class BatchResult(BaseModel):
    succeeded: int
    failed: int
    errors: List[BatchError] | None = None


router = APIRouter(tags=["orders"])


@router.patch(
    "/orders/statuses:batch",
    summary="Batch update order statuses / Пакетное обновление статусов",
    description=(
        "English: Updates statuses of multiple orders. Not-found items are returned in errors.\n\n"
        "Русский: Обновляет статусы нескольких заказов. Отсутствующие заказы возвращаются в errors."
    ),
    responses={200: {"description": "Batch result"}},
)
def orders_statuses_batch(items: List[OrderStatusUpdate]) -> Dict[str, Any]:
    md = MetaData()
    succeeded = 0
    errors: List[BatchError] = []
    with session_scope() as s:
        t_orders = Table("orders", md, autoload_with=s.bind)
        for idx, it in enumerate(items):
            res = s.execute(
                update(t_orders).where(t_orders.c.id == it.id).values(status=it.status)
            )
            if res.rowcount == 0:
                errors.append(BatchError(index=idx, code="not_found", message="order_not_found"))
            else:
                succeeded += 1
    return BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None).model_dump()


