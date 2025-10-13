from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query
from sqlalchemy import MetaData, Table, select

from ..db import session_scope


router = APIRouter(tags=["catalog"])  # публичные ручки каталога


@router.get(
    "/catalog/products",
    summary="Public catalog products / Публичный каталог товаров",
    description=(
        "English: Catalog from DB (no auth). Filter by full-text query q over title.\n\n"
        "Русский: Каталог из БД (без авторизации). Фильтр q по названию."
    ),
)
def list_catalog_products(q: Optional[str] = Query(default=None)):
    md = MetaData()
    with session_scope() as s:
        t = Table("products", md, autoload_with=s.bind)
        stmt = select(t)
        if q and hasattr(t.c, "title"):
            stmt = stmt.where(t.c.title.ilike(f"%{q}%"))
        rows = s.execute(stmt.order_by(t.c.updated_at.asc().nullsfirst())).mappings().all()
    return [dict(r) for r in rows]


@router.get(
    "/catalog/offers",
    summary="Public catalog offers / Публичный каталог предложений",
    description=(
        "English: Offers from DB (no auth). Filter by product_id.\n\n"
        "Русский: Предложения из БД (без авторизации). Фильтр по product_id."
    ),
)
def list_catalog_offers(product_id: Optional[str] = Query(default=None)):
    md = MetaData()
    with session_scope() as s:
        t = Table("offers", md, autoload_with=s.bind)
        stmt = select(t)
        if product_id:
            stmt = stmt.where(t.c.product_id == product_id)
        rows = s.execute(stmt.order_by(t.c.updated_at.asc().nullsfirst())).mappings().all()
    return [dict(r) for r in rows]


