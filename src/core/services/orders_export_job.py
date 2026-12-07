from __future__ import annotations

import io
from typing import Dict, Any

from fastapi.encoders import jsonable_encoder

from ..db import session_scope
from ..mw.tenant import integration_access_mode
from ..repositories.exports import ExportsRepository
from ..api.orders_list import _parse_dt
from sqlalchemy import MetaData, Table, select


def _export_orders_to_format(params: Dict[str, Any], tenant_id: str) -> str:
    updated_since = params.get("updated_since")
    limit = int(params.get("limit", 1000))
    fmt = params.get("format", "json")

    # Читаем напрямую из БД, как и ручка /orders
    since_dt = _parse_dt(updated_since) if updated_since else None
    with session_scope(tenant_id=tenant_id) as s:
        t = Table("orders", MetaData(), autoload_with=s.connection())
        stmt = select(t).where(t.c.tenant_id == tenant_id)
        if since_dt is not None and hasattr(t.c, "updated_at"):
            stmt = stmt.where(t.c.updated_at > since_dt)
        if hasattr(t.c, "updated_at"):
            stmt = stmt.order_by(t.c.updated_at.asc()).limit(limit)
        items = [dict(r) for r in s.execute(stmt).mappings().all()]

    if fmt == "json":
        import json

        return json.dumps(jsonable_encoder(items), ensure_ascii=False)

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
    owner = payload.get("tenant_id")
    if owner is None and integration_access_mode() == "saas":
        return
    tenant_id = owner if owner is not None else "default"
    content = _export_orders_to_format(params, tenant_id)
    with session_scope(tenant_id=tenant_id) as s:
        ExportsRepository(s).set_result(export_id, content, owner)
