from __future__ import annotations

import io
from typing import Dict, Any, List

from ..db import session_scope
from ..repositories.exports import ExportsRepository
from ..api.orders_list import _parse_dt
from sqlalchemy import MetaData, Table, select


def _export_orders_to_format(params: Dict[str, Any]) -> str:
    updated_since = params.get("updated_since")
    limit = int(params.get("limit", 1000))
    fmt = params.get("format", "json")

    # Читаем напрямую из БД, как и ручка /orders
    since_dt = _parse_dt(updated_since) if updated_since else None
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        stmt = select(t)
        try:
            from ..mw.tenant import get_tenant_id  # type: ignore

            tenant_id = get_tenant_id()
        except Exception:
            tenant_id = "default"
        if hasattr(t.c, "tenant_id"):
            stmt = stmt.where(t.c.tenant_id == tenant_id)
        if since_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at > since_dt)
        if hasattr(t.c, "updated_at"):
            stmt = stmt.order_by(t.c.updated_at.asc()).limit(limit)
        items = [dict(r) for r in s.execute(stmt).mappings().all()]

    if fmt == "json":
        import json

        return json.dumps(items, ensure_ascii=False)

    # CSV
    buf = io.StringIO()
    buf.write("id,status,channel,updated_at\n")
    for r in items:
        row = [str(r.get("id", "")), str(r.get("status", "")), str(r.get("channel", "")), str(r.get("updated_at", ""))]
        buf.write(",".join(x.replace(",", " ") for x in row))
    buf.write("\n")
    return buf.getvalue()


def handle_orders_export(payload: Dict[str, Any]) -> None:
    export_id = int(payload["export_id"])  # связь с таблицей exports
    params = dict(payload.get("params") or {})
    content = _export_orders_to_format(params)
    with session_scope() as s:
        ExportsRepository(s).set_result(export_id, content)
        s.commit()


