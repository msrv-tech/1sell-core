from __future__ import annotations

import io
from typing import Optional

from fastapi import APIRouter, Query, Response

from .orders_list import _decode_cursor, _encode_cursor, _parse_dt
from ..db import session_scope
from ..mw.tenant import get_tenant_id, integration_access_mode
from sqlalchemy import MetaData, Table, select
from ..repositories.exports import ExportsRepository
from ..services.inbox_worker import InboxWorker
from ..services.orders_export_job import handle_orders_export


router = APIRouter(tags=["orders"])


@router.get(
    "/orders/export",
    summary="Export orders / Экспорт заказов",
    description=(
        "English: Returns orders page in JSON or CSV with cursor headers.\n\n"
        "Русский: Возвращает страницу заказов в JSON или CSV с курсором в заголовках."
    ),
    responses={200: {"description": "OK"}},
)
def export_orders(
    response: Response,
    format: str = Query(default="json", pattern="^(json|csv)$"),  # noqa: A002 - FastAPI param name
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: Optional[str] = Query(default=None),
    updated_since: Optional[str] = Query(default=None),
    order_id: Optional[str] = Query(default=None, min_length=1, max_length=64),
):
    # фильтрация и сортировка идентичны /orders, но читаем напрямую из БД
    since_dt = _parse_dt(updated_since) if updated_since else None
    start = _decode_cursor(cursor) if cursor else 0

    tenant_id = get_tenant_id()
    with session_scope(tenant_id=tenant_id) as s:
        t = Table("orders", MetaData(), autoload_with=s.connection())
        stmt = select(t).where(t.c.tenant_id == tenant_id)
        if order_id is not None:
            stmt = stmt.where(t.c.id == order_id)
        if since_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at > since_dt)
        if hasattr(t.c, "updated_at"):
            stmt = stmt.order_by(t.c.updated_at.asc())
        rows = s.execute(stmt.order_by(t.c.updated_at, t.c.id).offset(max(0, start)).limit(limit + 1)).mappings().all()

    response.headers["Cache-Control"] = "private, no-store"
    has_next = len(rows) > limit
    page_rows = rows[:limit]
    if has_next:
        response.headers["X-Next-Cursor"] = _encode_cursor(start + len(page_rows))

    # Формирование результата
    if format == "json":
        response.media_type = "application/json"
        return [dict(r) for r in page_rows]

    buf = io.StringIO()
    buf.write("id,status,channel,updated_at\n")
    for r in page_rows:
        row = [str(r.get("id", "")), str(r.get("status", "")), str(r.get("channel", "")), str(r.get("updated_at", ""))]
        buf.write(",".join(x.replace(",", " ") for x in row))
        buf.write("\n")
    data = buf.getvalue().encode("utf-8")
    return Response(content=data, media_type="text/csv", headers={"Cache-Control": "private, no-store"})


@router.post(
    "/orders/export:enqueue",
    summary="Enqueue export / Поставить экспорт в очередь",
    description=(
        "English: Enqueues background export job and returns export_id.\n\n"
        "Русский: Ставит в очередь фоновый экспорт и возвращает export_id."
    ),
    responses={200: {"description": "Queued"}},
)
def export_orders_enqueue(
    result_format: str = Query(default="json", pattern="^(json|csv)$"),  # noqa: A002 - FastAPI param name
    updated_since: Optional[str] = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    # Создаём запись в exports и ставим джобу в очередь
    params = {"format": result_format, "updated_since": updated_since, "limit": limit}
    tenant_id = get_tenant_id()
    with session_scope(tenant_id=tenant_id) as s:
        repo = ExportsRepository(s)
        export_id = repo.create("orders", result_format, params, tenant_id)
        s.commit()

    # Для простоты в данном проекте запускаем воркер синхронно один раз, чтобы обработать задачу
    worker = InboxWorker({"orders_export": handle_orders_export})
    worker.enqueue("orders_export", {"export_id": export_id, "params": params, "tenant_id": tenant_id})
    worker.run_once()

    return {"export_id": export_id, "status": "queued"}


@router.get(
    "/internal/exports/{export_id}",
    summary="Download export / Скачать результат экспорта",
    responses={200: {"description": "Export content"}, 404: {"description": "Not found"}},
)
def get_export(export_id: int, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    with session_scope(tenant_id=get_tenant_id()) as s:
        repo = ExportsRepository(s)
        rec = repo.get(export_id, get_tenant_id(), include_legacy=integration_access_mode() == "on-prem")
    if not rec:
        return Response(status_code=404, headers={"Cache-Control": "private, no-store"})
    if rec.get("status") != "done" or not rec.get("content"):
        return {"status": rec.get("status")}
    content = rec["content"]
    media = "application/json" if rec.get("result_format") == "json" else "text/csv"
    return Response(content=content.encode("utf-8"), media_type=media, headers={"Cache-Control": "private, no-store"})


