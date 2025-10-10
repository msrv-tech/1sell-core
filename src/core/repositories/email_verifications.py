from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class EmailVerificationsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._table = Table("email_verifications", md, autoload_with=session.bind)

    def create(self, user_id: int, code: str, expires_at: datetime) -> int:
        res = self.session.execute(
            self._table.insert().values(user_id=user_id, code=code, expires_at=expires_at)
        )
        return int(res.inserted_primary_key[0])

    def get_valid(self, user_id: int, code: str) -> dict | None:
        now = datetime.now(timezone.utc)
        row = (
            self.session.execute(
                select(self._table).where(
                    self._table.c.user_id == user_id,
                    self._table.c.code == code,
                    self._table.c.consumed_at.is_(None),
                    self._table.c.expires_at > now,
                )
            )
            .mappings()
            .first()
        )
        return dict(row) if row else None

    def consume(self, verification_id: int) -> None:
        now = datetime.now(timezone.utc)
        self.session.execute(
            update(self._table).where(self._table.c.id == verification_id).values(consumed_at=now)
        )


