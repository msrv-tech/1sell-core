from __future__ import annotations

from sqlalchemy import MetaData, Table, select
from sqlalchemy.orm import Session


class OAuthAccountsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._table = Table("oauth_accounts", md, autoload_with=session.bind)

    def find(self, provider: str, subject: str) -> dict | None:
        row = (
            self.session.execute(
                select(self._table).where(self._table.c.provider == provider, self._table.c.subject == subject)
            )
            .mappings()
            .first()
        )
        return dict(row) if row else None

    def create(self, provider: str, subject: str, email: str | None, user_id: int) -> int:
        res = self.session.execute(
            self._table.insert().values(provider=provider, subject=subject, email=email, user_id=user_id)
        )
        return int(res.inserted_primary_key[0])


