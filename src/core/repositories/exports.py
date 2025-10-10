from __future__ import annotations

from sqlalchemy import MetaData, Table, select, update, Column, BigInteger, Text, JSON, TIMESTAMP, text
from sqlalchemy.exc import NoSuchTableError
from sqlalchemy.orm import Session


class ExportsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        try:
            self._table = Table("exports", md, autoload_with=session.bind)
        except NoSuchTableError:
            # Ленивая инициализация таблицы для тестов, если миграции не применены
            self._table = Table(
                "exports",
                md,
                Column("id", BigInteger, primary_key=True, autoincrement=True),
                Column("export_type", Text, nullable=False),
                Column("result_format", Text, nullable=False),
                Column("params", JSON, nullable=False),
                Column("status", Text, nullable=False, server_default=text("'pending'")),
                Column("content", Text, nullable=True),
                Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP")),
                Column("completed_at", TIMESTAMP(timezone=True), nullable=True),
            )
            md.create_all(session.bind)

    def create(self, export_type: str, result_format: str, params: dict) -> int:
        res = self.session.execute(
            self._table.insert().values(export_type=export_type, result_format=result_format, params=params)
        )
        # For PostgreSQL with autoincrement, inserted_primary_key should be available
        inserted_id = res.inserted_primary_key[0]
        return int(inserted_id)

    def set_result(self, export_id: int, content: str) -> None:
        self.session.execute(
            update(self._table)
            .where(self._table.c.id == export_id)
            .set({"status": "done", "content": content})
        )

    def get(self, export_id: int) -> dict | None:
        row = self.session.execute(select(self._table).where(self._table.c.id == export_id)).mappings().first()
        return dict(row) if row else None


