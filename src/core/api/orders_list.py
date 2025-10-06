from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, Response


router = APIRouter()


# Простейшее in-memory хранилище заказов для демо и тестов
_orders_store: List[Dict[str, Any]] = []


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


@router.get("/orders")
def list_orders(
    response: Response,
    updated_since: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: Optional[str] = Query(default=None),
):
    # Фильтрация по updated_since/status/channel
    since_dt = _parse_dt(updated_since) if updated_since else None

    filtered: List[Dict[str, Any]] = []
    for o in _orders_store:
        try:
            ou = _parse_dt(o["updated_at"])  # type: ignore[index]
        except Exception:
            # пропускаем некорректные записи
            continue
        if since_dt and not (ou > since_dt):
            continue
        if status and o.get("status") != status:
            continue
        if channel and o.get("channel") != channel:
            continue
        filtered.append(o)

    # Сортировка по updated_at по возрастанию
    filtered.sort(key=lambda x: _parse_dt(x["updated_at"]))

    start = _decode_cursor(cursor) if cursor else 0
    start = max(0, min(start, len(filtered)))
    page = filtered[start : start + limit]

    # Watermark: updated_at последнего элемента страницы, либо исходный updated_since
    if page:
        wm = page[-1]["updated_at"]
    else:
        wm = updated_since or ""
    if wm:
        response.headers["X-Next-Updated-Since"] = wm

    # Курсор для следующей страницы (если понадобится в будущем)
    # Мы не возвращаем его в теле, контракт не требует; потребитель может
    # передавать его обратно, если он известен из контекста клиента
    # (оставлено для возможного расширения)
    # next_cursor = _encode_cursor(start + len(page)) if start + len(page) < len(filtered) else None

    return page


# Вспомогательная функция только для тестов
def _set_orders_for_tests(orders: List[Dict[str, Any]]) -> None:
    global _orders_store
    _orders_store = list(orders)


