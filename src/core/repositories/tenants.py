from __future__ import annotations

from typing import Optional

from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session


class TenantsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self._table = Table("tenants", MetaData(), autoload_with=session.bind)

    def list_all(self) -> list[dict]:
        rows = self.session.execute(select(self._table).order_by(self._table.c.created_at.desc())).mappings().all()
        return [dict(r) for r in rows]

    def create(self, tenant_id: str, name: str) -> None:
        stmt = pg_insert(self._table).values(id=tenant_id, name=name)
        stmt = stmt.on_conflict_do_nothing(index_elements=[self._table.c.id])
        self.session.execute(stmt)

    def set_enabled(self, tenant_id: str, enabled: bool) -> int:
        res = self.session.execute(update(self._table).where(self._table.c.id == tenant_id).values(enabled=enabled))
        return res.rowcount or 0


