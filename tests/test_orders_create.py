import os
import uuid

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"
client = TestClient(create_app())


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_create_order():
    # Используем существующий офер из демо данных
    order_id = f"o-dev-{uuid.uuid4().hex[:8]}"
    payload = {
        "id": order_id,
        "status": "new",
        "channel": "web",
        "total": 899.0,
        "items": [{"offer_id": "KT001-104", "qty": 1, "price": 899.0}],
    }
    r = client.post("/api/v1/orders", json=payload)
    assert r.status_code == 201
    assert r.json()["id"] == payload["id"]


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_create_order_conflict():
    # Используем существующий офер из демо данных
    order_id = f"o-dev-{uuid.uuid4().hex[:8]}"
    payload = {
        "id": order_id,
        "status": "new",
        "channel": "web",
        "total": 1299.0,
        "items": [{"offer_id": "KJ002-104", "qty": 1, "price": 1299.0}],
    }
    r1 = client.post("/api/v1/orders", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/orders", json=payload)
    assert r2.status_code == 409
