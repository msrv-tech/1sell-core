from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class UserSessionsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._table = Table("user_sessions", md, autoload_with=session.bind)

    def create(self, user_id: int, refresh_token: str, expires_at: datetime) -> int:
        res = self.session.execute(
            self._table.insert().values(user_id=user_id, refresh_token=refresh_token, expires_at=expires_at)
        )
        return int(res.inserted_primary_key[0])

    def get_valid(self, refresh_token: str) -> dict | None:
        now = datetime.now(timezone.utc)
        row = (
            self.session.execute(
                select(self._table).where(
                    self._table.c.refresh_token == refresh_token,
                    self._table.c.revoked_at.is_(None),
                    self._table.c.expires_at > now,
                )
            )
            .mappings()
            .first()
        )
        return dict(row) if row else None

    def revoke(self, refresh_token: str) -> None:
        now = datetime.now(timezone.utc)
        self.session.execute(
            update(self._table).where(self._table.c.refresh_token == refresh_token).values(revoked_at=now)
        )


