from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.mw.idempotency import IdempotencyMiddleware


def build_app():
    app = FastAPI()

    @app.post("/echo")
    async def echo(body: dict):  # noqa: ANN201 - fastapi infers
        return body

    app.add_middleware(IdempotencyMiddleware, ttl_seconds=10)
    return app


def test_idempotency_same_body_returns_same_response():
    app = build_app()
    client = TestClient(app)
    headers = {"Idempotency-Key": "K1"}
    p = {"a": 1}
    r1 = client.post("/echo", json=p, headers=headers)
    r2 = client.post("/echo", json=p, headers=headers)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json() == r2.json()


def test_idempotency_conflict_different_body():
    app = build_app()
    client = TestClient(app)
    headers = {"Idempotency-Key": "K2"}
    r1 = client.post("/echo", json={"a": 1}, headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/echo", json={"a": 2}, headers=headers)
    assert r2.status_code == 409


