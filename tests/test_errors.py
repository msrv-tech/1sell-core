from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.core.api.errors import register_error_handlers
from src.core.logging import TraceLoggingMiddleware, setup_json_logging


def build_app():
    app = FastAPI()

    @app.get("/boom")
    def boom():  # noqa: ANN201 - FastAPI infers
        raise HTTPException(status_code=404, detail="not_found")

    @app.get("/crash")
    def crash():  # noqa: ANN201 - FastAPI infers
        raise RuntimeError("fail")

    register_error_handlers(app)
    app.add_middleware(TraceLoggingMiddleware)
    return app


def test_http_error_payload():
    setup_json_logging()
    app = build_app()
    client = TestClient(app)
    r = client.get("/boom")
    assert r.status_code == 404
    data = r.json()
    assert set(data.keys()) == {"error"}
    err = data["error"]
    assert err["code"] == "http_error"
    assert err["message"] == "not_found"
    assert "trace_id" in err


def test_internal_error_payload():
    setup_json_logging()
    app = build_app()
    client = TestClient(app, raise_server_exceptions=False)
    r = client.get("/crash")
    assert r.status_code == 500
    err = r.json()["error"]
    assert err["code"] == "internal_error"
    assert "trace_id" in err


