from __future__ import annotations

from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class UsersRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._users = Table("users", md, autoload_with=session.bind)

    def get_by_email(self, email: str) -> dict | None:
        row = self.session.execute(select(self._users).where(self._users.c.email == email)).mappings().first()
        return dict(row) if row else None

    def create(self, email: str, password_hash: str) -> int:
        res = self.session.execute(self._users.insert().values(email=email, password_hash=password_hash))
        return int(res.inserted_primary_key[0])

    def confirm(self, user_id: int) -> None:
        self.session.execute(update(self._users).where(self._users.c.id == user_id).values(is_confirmed=True))


