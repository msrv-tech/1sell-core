from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import MetaData, Table, delete

from ..db import session_scope


def cleanup_expired() -> int:
    md = MetaData()
    with session_scope() as s:
        t = Table("idempotency", md, autoload_with=s.bind)
        stmt = delete(t).where(t.c.expires_at.isnot(None)).where(t.c.expires_at < datetime.now(timezone.utc))
        res = s.execute(stmt)
        return res.rowcount or 0


