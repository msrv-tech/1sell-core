from __future__ import annotations

from sqlalchemy import MetaData, Table, select, text, update
from sqlalchemy.orm import Session


class ApiKeysRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self._table = Table("api_keys", MetaData(), autoload_with=session.bind)

    @staticmethod
    def active_binding(session: Session, key: str) -> tuple[str, str] | None:
        row = session.execute(text("""
            SELECT k.tenant_id, k.role
            FROM api_keys AS k
            JOIN tenants AS t ON t.id = k.tenant_id
            WHERE k.key = :key AND k.enabled AND t.enabled AND t.id <> ''
        """), {"key": key}).one_or_none()
        return (row.tenant_id, row.role) if row else None

    def list_all(self) -> list[dict]:
        rows = self.session.execute(select(self._table)).mappings().all()
        return [dict(r) for r in rows]

    def create(self, key: str, role: str, tenant_id: str | None = None) -> None:
        self.session.execute(self._table.insert().values(key=key, role=role, tenant_id=tenant_id))

    def set_enabled(self, key: str, enabled: bool) -> int:
        res = self.session.execute(update(self._table).where(self._table.c.key == key).values(enabled=enabled))
        return res.rowcount or 0


