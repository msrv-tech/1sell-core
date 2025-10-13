from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query, Response


router = APIRouter(tags=["orders"])  # общая безопасность подключена через middleware


def _parse_dt(value: str) -> datetime:
    # Поддержка ISO-8601, включая Z
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _encode_cursor(pos: int) -> str:
    return base64.urlsafe_b64encode(json.dumps({"pos": pos}).encode("utf-8")).decode("ascii")


def _decode_cursor(token: str) -> int:
    try:
        data = json.loads(base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8"))
        return int(data.get("pos", 0))
    except Exception:
        return 0


@router.get(
    "/orders",
    summary="List orders / Список заказов",
    description=(
        "English: Returns a paginated list of orders filtered by status/channel and watermark updated_since.\n\n"
        "Русский: Возвращает постраничный список заказов с фильтрацией по статусу/каналу/пользователю и датам; поддерживает updated_since."
    ),
    responses={
        200: {
            "description": "List of orders",
            "content": {
                "application/json": {
                    "examples": {
                        "sample": {
                            "value": [{"id": "o1", "status": "new", "channel": "web", "updated_at": "2025-01-01T00:00:00Z"}]
                        }
                    }
                }
            },
        },
    },
)
def list_orders(
    response: Response,
    updated_since: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user_id: Optional[str] = Query(default=None, description="Filter by account user id / Фильтр по пользователю"),
    date_from: Optional[str] = Query(default=None, description="ISO-8601, inclusive / Нижняя граница даты"),
    date_to: Optional[str] = Query(default=None, description="ISO-8601, inclusive / Верхняя граница даты"),
    channel: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: Optional[str] = Query(default=None),
):
    since_dt = _parse_dt(updated_since) if updated_since else None
    df_dt = _parse_dt(date_from) if date_from else None
    dt_dt = _parse_dt(date_to) if date_to else None
    # Читаем из БД с теми же параметрами и пагинацией по offset/cursor
    from sqlalchemy import MetaData, Table, select
    from ..db import session_scope

    start = _decode_cursor(cursor) if cursor else 0
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        stmt = select(t)
        # фильтрация по тенанту (дополнительно к RLS)
        try:
            from ..mw.tenant import get_tenant_id  # type: ignore

            tenant_id = get_tenant_id()
        except Exception:
            tenant_id = "default"
        if hasattr(t.c, "tenant_id"):
            stmt = stmt.where(t.c.tenant_id == tenant_id)
        if since_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at > since_dt)
        if status is not None and hasattr(t.c, "status"):
            stmt = stmt.where(t.c.status == status)
        if channel is not None and hasattr(t.c, "channel"):
            stmt = stmt.where(t.c.channel == channel)
        if user_id is not None and hasattr(t.c, "user_id"):
            stmt = stmt.where(t.c.user_id == user_id)
        if df_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at >= df_dt)
        if dt_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at <= dt_dt)
        # Заказ по возрастанию updated_at
        if hasattr(t.c, "updated_at"):
            stmt = stmt.order_by(t.c.updated_at.asc())
        # Берём на один больше для определения наличия следующей страницы
        rows = (
            s.execute(stmt.offset(max(0, start)).limit(limit + 1)).mappings().all()
        )
    has_next = len(rows) > limit
    page_rows = rows[:limit]
    result = [dict(r) for r in page_rows]
    # Заголовки курсора/водяного знака
    if page_rows and "updated_at" in page_rows[-1]:
        response.headers["X-Next-Updated-Since"] = (
            page_rows[-1]["updated_at"].isoformat().replace("+00:00", "Z")
            if hasattr(page_rows[-1]["updated_at"], "isoformat")
            else str(page_rows[-1]["updated_at"])
        )
    if has_next:
        response.headers["X-Next-Cursor"] = _encode_cursor(start + len(page_rows))
    return result


# In-memory helper удалён: ручка всегда читает из БД


