from __future__ import annotations

import io
from typing import Optional

from fastapi import APIRouter, Query, Response

from .orders_list import _decode_cursor, _encode_cursor, _parse_dt
from . import orders_list as _ol
from ..db import session_scope
from ..repositories.exports import ExportsRepository
from ..services.inbox_worker import InboxWorker
from ..services.orders_export_job import handle_orders_export


router = APIRouter()


@router.get("/orders/export")
def export_orders(
    response: Response,
    format: str = Query(default="json", pattern="^(json|csv)$"),  # noqa: A002 - FastAPI param name
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: Optional[str] = Query(default=None),
    updated_since: Optional[str] = Query(default=None),
):
    # фильтрация и сортировка идентичны /orders
    since_dt = _parse_dt(updated_since) if updated_since else None
    filtered = []
    # Копируем актуальный срез, чтобы изменения в других тестах не влияли в процессе
    current = list(_ol._orders_store)
    for o in current:
        try:
            ou = _parse_dt(o["updated_at"])  # type: ignore[index]
        except Exception:
            continue
        if since_dt and not (ou > since_dt):
            continue
        filtered.append(o)
    filtered.sort(key=lambda x: _parse_dt(x["updated_at"]))

    start = _decode_cursor(cursor) if cursor else 0
    start = max(0, min(start, len(filtered)))
    page = filtered[start : start + limit]
    next_pos = start + len(page)
    if next_pos < len(filtered):
        response.headers["X-Next-Cursor"] = _encode_cursor(next_pos)

    if format == "json":
        response.media_type = "application/json"
        return page

    # CSV
    buf = io.StringIO()
    # простые поля: id,status,channel,updated_at
    buf.write("id,status,channel,updated_at\n")
    for r in page:
        row = [str(r.get("id", "")), str(r.get("status", "")), str(r.get("channel", "")), str(r.get("updated_at", ""))]
        buf.write(",".join(x.replace(",", " ") for x in row))
        buf.write("\n")
    data = buf.getvalue().encode("utf-8")
    return Response(content=data, media_type="text/csv")


@router.post("/orders/export:enqueue")
def export_orders_enqueue(
    result_format: str = Query(default="json", pattern="^(json|csv)$"),  # noqa: A002 - FastAPI param name
    updated_since: Optional[str] = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    # Создаём запись в exports и ставим джобу в очередь
    params = {"format": result_format, "updated_since": updated_since, "limit": limit}
    with session_scope() as s:
        repo = ExportsRepository(s)
        export_id = repo.create("orders", result_format, params)
        s.commit()

    # Для простоты в данном проекте запускаем воркер синхронно один раз, чтобы обработать задачу
    worker = InboxWorker({"orders_export": handle_orders_export})
    worker.enqueue("orders_export", {"export_id": export_id, "params": params})
    worker.run_once()

    return {"export_id": export_id, "status": "queued"}


@router.get("/internal/exports/{export_id}")
def get_export(export_id: int):
    with session_scope() as s:
        repo = ExportsRepository(s)
        rec = repo.get(export_id)
    if not rec:
        return Response(status_code=404)
    if rec.get("status") != "done" or not rec.get("content"):
        return {"status": rec.get("status")}
    content = rec["content"]
    media = "application/json" if rec.get("result_format") == "json" else "text/csv"
    return Response(content=content.encode("utf-8"), media_type=media)


