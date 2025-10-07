from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.mw.idempotency_mem import IdempotencyMemoryMiddleware


def build_app():
    app = FastAPI()

    @app.post("/echo")
    async def echo(body: dict):  # noqa: ANN201 - fastapi infers
        return body

    app.add_middleware(IdempotencyMemoryMiddleware, ttl_seconds=10)
    return app


def test_idempotency_mem_same_body():
    app = build_app()
    client = TestClient(app)
    headers = {"Idempotency-Key": "MM1"}
    p = {"x": 1}
    r1 = client.post("/echo", json=p, headers=headers)
    r2 = client.post("/echo", json=p, headers=headers)
    assert r1.json() == r2.json()


def test_idempotency_mem_conflict():
    app = build_app()
    client = TestClient(app)
    headers = {"Idempotency-Key": "MM2"}
    client.post("/echo", json={"x": 1}, headers=headers)
    r2 = client.post("/echo", json={"x": 2}, headers=headers)
    assert r2.status_code == 409


