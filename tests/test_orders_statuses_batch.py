import os
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"
client = TestClient(create_app())


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_orders_statuses_batch_partial_success():
    updated_before = datetime(2020, 1, 1, tzinfo=timezone.utc)
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        s.execute(pg_insert(t_orders).values(id="ord-ok", status="new", updated_at=updated_before)
                  .on_conflict_do_nothing(index_elements=[t_orders.c.id]))

    payload = [
        {"id": "ord-ok", "status": "paid"},
        {"id": f"missing-{uuid.uuid4().hex[:6]}", "status": "paid"},
    ]
    r = client.patch("/api/v1/orders/statuses:batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 1
    assert data["errors"][0]["code"] == "not_found"
    query = select(t_orders.c.updated_at).where(t_orders.c.id == "ord-ok")
    with session_scope() as s:
        changed_at = s.scalar(query)
        assert changed_at > updated_before
    assert client.patch("/api/v1/orders/statuses:batch", json=payload).status_code == 200
    with session_scope() as s:
        assert s.scalar(query) == changed_at


