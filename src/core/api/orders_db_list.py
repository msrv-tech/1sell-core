from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query, Response
from sqlalchemy import MetaData, Table, select

from ..db import session_scope


router = APIRouter()


def _parse_dt(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.get("/orders_db")
def list_orders_db(
    response: Response,
    updated_since: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
):
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        stmt = select(t)
        # Явная фильтрация по тенанту на уровне приложения (дополнительно к RLS)
        try:
            from ..mw.tenant import get_tenant_id  # type: ignore

            tenant_id = get_tenant_id()
        except Exception:
            tenant_id = "default"
        if hasattr(t.c, "tenant_id"):
            stmt = stmt.where(t.c.tenant_id == tenant_id)
        if updated_since:
            stmt = stmt.where(t.c.updated_at > _parse_dt(updated_since))
        stmt = stmt.order_by(t.c.updated_at.asc()).limit(limit)
        rows = s.execute(stmt).mappings().all()
    if rows and rows[-1]["updated_at"] is not None:
        response.headers["X-Next-Updated-Since"] = rows[-1]["updated_at"].isoformat().replace("+00:00", "Z")
    return [dict(r) for r in rows]


