from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from sqlalchemy import MetaData, Table, select

from src.core.db import session_scope


DEFAULT_TABLES_EXPORT_ORDER: list[str] = [
    # parents first
    "products",
    "offers",
    "prices",
    "stocks",
    "orders",
    "order_items",
    "api_keys",
    "tenants",
    "audit_logs",
    "incoming_events",
    "inbox_jobs",
]


def backup_db(target_file: str | Path, tables: Iterable[str] | None = None) -> None:
    path = Path(target_file)
    md = MetaData()
    export_tables = list(tables or DEFAULT_TABLES_EXPORT_ORDER)
    dump: dict[str, list[dict]] = {}
    with session_scope() as s:
        for name in export_tables:
            try:
                t = Table(name, md, autoload_with=s.bind)
            except Exception:
                continue  # таблицы может не быть — пропускаем
            rows = s.execute(select(t)).mappings().all()
            dump[name] = [dict(r) for r in rows]
    def _convert(obj):
        # конвертируем Decimal/Datetime и пр. в строки для JSON
        try:
            import decimal
            if isinstance(obj, decimal.Decimal):
                return float(obj)
        except Exception:
            pass
        try:
            import datetime as _dt
            if isinstance(obj, (_dt.datetime, _dt.date, _dt.time)):
                return obj.isoformat()
        except Exception:
            pass
        return str(obj)

    path.write_text(json.dumps(dump, ensure_ascii=False, indent=2, default=_convert), encoding="utf-8")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Backup Postgres to JSON")
    parser.add_argument("output", help="Path to write JSON dump")
    args = parser.parse_args()
    backup_db(args.output)


