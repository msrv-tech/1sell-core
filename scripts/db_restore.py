from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import MetaData, Table

from src.core.db import session_scope


def restore_db(source_file: str | Path) -> None:
    data = json.loads(Path(source_file).read_text(encoding="utf-8"))
    md = MetaData()
    with session_scope() as s:
        # удаляем в обратном порядке зависимостей
        for name in list(data.keys())[::-1]:
            try:
                t = Table(name, md, autoload_with=s.bind)
            except Exception:
                continue
            s.execute(t.delete())
        # вставляем в исходном порядке
        for name, rows in data.items():
            try:
                t = Table(name, md, autoload_with=s.bind)
            except Exception:
                continue
            for r in rows:
                s.execute(t.insert().values(**r))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Restore Postgres from JSON dump")
    parser.add_argument("input", help="Path to read JSON dump")
    args = parser.parse_args()
    restore_db(args.input)


