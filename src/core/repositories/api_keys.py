from __future__ import annotations

from typing import Optional

from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class ApiKeysRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self._table = Table("api_keys", MetaData(), autoload_with=session.bind)

    def list_all(self) -> list[dict]:
        rows = self.session.execute(select(self._table)).mappings().all()
        return [dict(r) for r in rows]

    def create(self, key: str, role: str) -> None:
        self.session.execute(self._table.insert().values(key=key, role=role))

    def set_enabled(self, key: str, enabled: bool) -> int:
        res = self.session.execute(update(self._table).where(self._table.c.key == key).values(enabled=enabled))
        return res.rowcount or 0


