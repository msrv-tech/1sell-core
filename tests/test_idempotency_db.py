import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.mw.idempotency_db import IdempotencyDBMiddleware


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_idempotency_db_same_body():
    app = FastAPI()

    @app.post("/echo")
    async def echo(body: dict):  # noqa: ANN201 - fastapi infers
        return body

    app.add_middleware(IdempotencyDBMiddleware, ttl_hours=1)
    client = TestClient(app)
    headers = {"Idempotency-Key": "D1"}
    p = {"a": 1}
    r1 = client.post("/echo", json=p, headers=headers)
    r2 = client.post("/echo", json=p, headers=headers)
    assert r1.status_code == 200
    assert r1.json() == r2.json()


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_idempotency_db_conflict():
    app = FastAPI()

    @app.post("/echo")
    async def echo(body: dict):  # noqa: ANN201 - fastapi infers
        return body

    app.add_middleware(IdempotencyDBMiddleware, ttl_hours=1)
    client = TestClient(app)
    headers = {"Idempotency-Key": "D2"}
    client.post("/echo", json={"a": 1}, headers=headers)
    r2 = client.post("/echo", json={"a": 2}, headers=headers)
    assert r2.status_code == 409


