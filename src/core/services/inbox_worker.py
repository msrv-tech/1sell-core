from __future__ import annotations

import datetime as dt
from typing import Callable

from sqlalchemy import MetaData, Table, select, update

from ..db import session_scope
from ..mw.tenant import get_tenant_id


class InboxWorker:
    def __init__(self, handlers: dict[str, Callable[[dict], None]], *, tenant_id: str | None = None) -> None:
        self.handlers = handlers
        self.tenant_id = get_tenant_id() if tenant_id is None else tenant_id
        if not self.tenant_id:
            raise ValueError("Inbox worker requires a tenant")

    def _table(self, session) -> Table:
        return Table("inbox_jobs", MetaData(), autoload_with=session.connection())

    def enqueue(self, job_type: str, payload: dict, max_attempts: int = 3) -> None:
        with session_scope(tenant_id=self.tenant_id) as session:
            table = self._table(session)
            session.execute(table.insert().values(
                tenant_id=self.tenant_id, job_type=job_type, payload=payload, max_attempts=max_attempts,
            ))

    def run_once(self) -> int:
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope(tenant_id=self.tenant_id) as session:
            table = self._table(session)
            due = select(table).where(
                table.c.tenant_id == self.tenant_id,
                table.c.status == "pending",
                table.c.next_run_at <= now,
            ).order_by(table.c.id).limit(10).with_for_update(skip_locked=True).cte()
            rows = session.execute(
                update(table).where(table.c.id == due.c.id)
                .values(status="processing", updated_at=now).returning(table)
            ).mappings().all()

        processed = 0
        for row in rows:
            handler = self.handlers.get(row["job_type"])
            if handler is None:
                result = {"status": "failed", "last_error": "no_handler"}
            else:
                try:
                    handler({**row["payload"], "tenant_id": self.tenant_id})
                    result = {"status": "done"}
                except Exception as exc:
                    attempts = row["attempts"] + 1
                    result = {
                        "status": "failed" if attempts >= row["max_attempts"] else "pending",
                        "attempts": attempts, "last_error": str(exc), "next_run_at": now,
                    }
                processed += 1
            with session_scope(tenant_id=self.tenant_id) as session:
                session.execute(update(table).where(
                    table.c.id == row["id"], table.c.tenant_id == self.tenant_id,
                ).values(updated_at=now, **result))
        return processed
