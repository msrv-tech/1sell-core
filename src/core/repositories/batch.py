from __future__ import annotations

import hashlib
import json

from sqlalchemy import MetaData, Table, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session


class BatchRepository:
    def __init__(self, session: Session, tenant_id: str, operation: str) -> None:
        self.session = session
        self.tenant_id = tenant_id
        self.metadata = MetaData()
        self.operation = operation

    def lock(self) -> None:
        # Overlapping batches for a tenant acquire product locks in request order.
        # Serialize them to avoid deadlocks and commit replays with their writes.
        scope = json.dumps([self.operation, self.tenant_id])
        self.session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(scope, 0))))

    def get_replay(self, key: str):
        table = Table("idempotency", self.metadata, autoload_with=self.session.connection())
        scoped_key = self._replay_key(key)
        return self.session.execute(
            select(table.c.body_hash, table.c.content).where(
                table.c.key == scoped_key, table.c.tenant_id == self.tenant_id, table.c.expires_at > func.clock_timestamp()
            )
        ).one_or_none()

    def save_replay(self, key: str, body_hash: str, response: bytes) -> None:
        table = Table("idempotency", self.metadata, autoload_with=self.session.connection())
        stmt = insert(table).values(
            key=self._replay_key(key),
            tenant_id=self.tenant_id,
            body_hash=body_hash,
            content=response,
            status_code=200,
            expires_at=func.clock_timestamp() + text("interval '72 hours'"),
        )
        self.session.execute(
            stmt.on_conflict_do_update(
                index_elements=[table.c.tenant_id, table.c.key],
                set_={
                    "body_hash": stmt.excluded.body_hash,
                    "content": stmt.excluded.content,
                    "expires_at": stmt.excluded.expires_at,
                },
            )
        )

    def _replay_key(self, key: str) -> str:
        scope = json.dumps([self.tenant_id, key])
        return self.operation + ":" + hashlib.sha256(scope.encode()).hexdigest()
