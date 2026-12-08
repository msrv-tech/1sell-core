from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import MetaData, Table, case, func, update

from ..db import session_scope
from ..mw.tenant import get_tenant_id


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
    tenant_id = get_tenant_id()
    with session_scope(tenant_id=tenant_id) as s:
        t_orders = Table("orders", md, autoload_with=s.connection())
        for idx, it in enumerate(items):
            res = s.execute(
                update(t_orders).where(t_orders.c.id == it.id, t_orders.c.tenant_id == tenant_id).values(
                    status=it.status,
                    updated_at=case(
                        (t_orders.c.status.is_distinct_from(it.status), func.clock_timestamp()),
                        else_=t_orders.c.updated_at,
                    ),
                )
            )
            if res.rowcount == 0:
                errors.append(BatchError(index=idx, code="not_found", message="order_not_found"))
            else:
                succeeded += 1
    return BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None).model_dump()


