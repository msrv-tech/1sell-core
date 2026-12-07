from __future__ import annotations

from sqlalchemy import MetaData, Table, or_, select, update
from sqlalchemy.orm import Session


class ExportsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self._table = Table("exports", MetaData(), autoload_with=session.connection())

    def create(self, export_type: str, result_format: str, params: dict, tenant_id: str) -> int:
        result = self.session.execute(
            self._table.insert().values(
                export_type=export_type, result_format=result_format, params=params, tenant_id=tenant_id
            )
        )
        return int(result.inserted_primary_key[0])

    def set_result(self, export_id: int, content: str, tenant_id: str | None) -> None:
        self.session.execute(
            update(self._table)
            .where(self._table.c.id == export_id, self._table.c.tenant_id == tenant_id)
            .values(status="done", content=content)
        )

    def get(self, export_id: int, tenant_id: str, *, include_legacy: bool = False) -> dict | None:
        ownership = self._table.c.tenant_id == tenant_id
        if include_legacy:
            ownership = or_(ownership, self._table.c.tenant_id.is_(None))
        row = self.session.execute(
            select(self._table).where(self._table.c.id == export_id, ownership)
        ).mappings().first()
        return dict(row) if row else None
