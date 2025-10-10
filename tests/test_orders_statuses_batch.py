import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.app import create_app
from src.core.db import session_scope


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"
client = TestClient(create_app())


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_orders_statuses_batch_partial_success():
    # seed two orders
    with session_scope() as s:
        md = MetaData()
        t_orders = Table("orders", md, autoload_with=s.bind)
        s.execute(pg_insert(t_orders).values(id="ord-ok", status="new").on_conflict_do_nothing(index_elements=[t_orders.c.id]))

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


