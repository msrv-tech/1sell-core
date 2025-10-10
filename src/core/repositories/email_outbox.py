from __future__ import annotations

from sqlalchemy import MetaData, Table
from sqlalchemy.orm import Session


class EmailOutboxRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._table = Table("email_outbox", md, autoload_with=session.bind)

    def enqueue(self, to_email: str, subject: str, body: str, locale: str, template: str, payload: dict | None = None) -> int:
        res = self.session.execute(
            self._table.insert().values(
                to_email=to_email, subject=subject, body=body, locale=locale, template=template, payload=payload or {}
            )
        )
        return int(res.inserted_primary_key[0])


