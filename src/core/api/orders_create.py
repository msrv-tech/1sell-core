from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import MetaData, Table, insert

from ..db import session_scope


class OrderItemIn(BaseModel):
    offer_id: str
    qty: float = Field(gt=0)
    price: float | None = None


class OrderIn(BaseModel):
    id: str
    status: str = Field(min_length=1)
    channel: str | None = None
    total: float | None = None
    items: List[OrderItemIn]


router = APIRouter()


@router.post("/orders", status_code=201)
def create_order(payload: OrderIn) -> Dict[str, Any]:
    md = MetaData()
    with session_scope() as s:
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_items = Table("order_items", md, autoload_with=s.bind)

        # Проверка существования
        existing = s.execute(t_orders.select().where(t_orders.c.id == payload.id)).first()
        if existing:
            # В OAS фронт ожидает объект ошибки с code/message → FastAPI глобальные хендлеры обёрнут
            raise HTTPException(status_code=409, detail="Order already exists")

        s.execute(
            insert(t_orders).values(
                id=payload.id,
                status=payload.status,
                channel=payload.channel,
                total=payload.total,
            )
        )
        for it in payload.items:
            s.execute(
                insert(t_items).values(
                    order_id=payload.id,
                    offer_id=it.offer_id,
                    qty=it.qty,
                    price=it.price,
                )
            )

    return {"id": payload.id}


