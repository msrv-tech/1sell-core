from __future__ import annotations

import io
from typing import Dict, Any, List

from ..db import session_scope
from ..repositories.exports import ExportsRepository
from ..api.orders_list import _parse_dt
from .. import api as _api  # type: ignore


def _export_orders_to_format(params: Dict[str, Any]) -> str:
    # Используем память из orders_list для демо
    from ..api import orders_list as _ol

    updated_since = params.get("updated_since")
    limit = int(params.get("limit", 1000))
    fmt = params.get("format", "json")

    # Фильтрация как в /orders
    since_dt = _parse_dt(updated_since) if updated_since else None
    items: List[Dict[str, Any]] = []
    for o in list(_ol._orders_store):
        try:
            ou = _ol._parse_dt(o["updated_at"])  # type: ignore[index]
        except Exception:
            continue
        if since_dt and not (ou > since_dt):
            continue
        items.append(o)
    items.sort(key=lambda x: _ol._parse_dt(x["updated_at"]))
    items = items[:limit]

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


