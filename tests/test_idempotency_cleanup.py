from datetime import datetime, timedelta, timezone

from sqlalchemy import MetaData, Table, insert, select

from src.core.db import session_scope
from src.core.services.idempotency_cleanup import cleanup_expired


def test_idempotency_cleanup_removes_expired():
    md = MetaData()
    with session_scope() as s:
        t = Table("idempotency", md, autoload_with=s.bind)
        s.execute(t.delete())
        # expired
        s.execute(
            insert(t).values(
                key="k1",
                body_hash="h",
                status_code=200,
                headers={},
                content=b"{}",
                expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
            )
        )
        # not expired
        s.execute(
            insert(t).values(
                key="k2",
                body_hash="h",
                status_code=200,
                headers={},
                content=b"{}",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
    removed = cleanup_expired()
    assert removed >= 1
    with session_scope() as s:
        t = Table("idempotency", md, autoload_with=s.bind)
        keys = [r[0] for r in s.execute(select(t.c.key)).fetchall()]
        assert "k1" not in keys
        assert "k2" in keys


