from __future__ import annotations

import datetime as dt
from typing import Callable, Dict

from sqlalchemy import MetaData, Table, and_, select, update

from ..db import session_scope


JobHandler = Callable[[dict], None]


class InboxWorker:
    def __init__(self, handlers: Dict[str, JobHandler]) -> None:
        self.handlers = handlers

    def _table(self, session) -> Table:  # type: ignore[override]
        return Table("inbox_jobs", MetaData(), autoload_with=session.bind)

    def enqueue(self, job_type: str, payload: dict, max_attempts: int = 3) -> None:
        with session_scope() as s:
            t = self._table(s)
            s.execute(t.insert().values(job_type=job_type, payload=payload, max_attempts=max_attempts))
            s.commit()

    def run_once(self) -> int:
        now = dt.datetime.utcnow()
        processed = 0
        with session_scope() as s:
            t = self._table(s)
            due = (
                s.execute(
                    select(t).where(and_(t.c.status == "pending", t.c.next_run_at <= now)).limit(10)
                )
                .mappings()
                .all()
            )
            for row in due:
                handler = self.handlers.get(row["job_type"], None)
                if handler is None:
                    s.execute(
                        update(t)
                        .where(t.c.id == row["id"])
                        .values(status="failed", last_error="no_handler", updated_at=now)
                    )
                    continue
                # помечаем задачу как обрабатываемую, чтобы избежать двойной обработки
                s.execute(update(t).where(t.c.id == row["id"]).values(status="processing", updated_at=now))
                s.commit()
                try:
                    handler(dict(row["payload"]))
                    s.execute(update(t).where(t.c.id == row["id"]).values(status="done", updated_at=now))
                except Exception as exc:  # noqa: BLE001 - логика ретраев
                    attempts = row["attempts"] + 1
                    if attempts >= row["max_attempts"]:
                        s.execute(
                            update(t)
                            .where(t.c.id == row["id"]) 
                            .values(status="failed", attempts=attempts, last_error=str(exc), updated_at=now)
                        )
                    else:
                        # без задержки: следующая попытка доступна при следующем запуске воркера
                        next_time = now
                        s.execute(
                            update(t)
                            .where(t.c.id == row["id"]) 
                            .values(
                                status="pending",
                                attempts=attempts,
                                next_run_at=next_time,
                                last_error=str(exc),
                                updated_at=now,
                            )
                        )
                processed += 1
            s.commit()
        return processed


