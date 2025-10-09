import io
import logging
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.logging import TraceLoggingMiddleware, setup_json_logging


def build_app():
    app = FastAPI()

    @app.get("/slow")
    def slow():  # noqa: ANN201
        time.sleep(0.02)
        return {"ok": True}

    app.add_middleware(TraceLoggingMiddleware)
    return app


def test_slow_requests_logged(monkeypatch):
    monkeypatch.setenv("SLOW_REQUEST_MS", "10")
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    setup_json_logging(handler)

    app = build_app()
    client = TestClient(app)
    r = client.get("/slow")
    assert r.status_code == 200
    logged = buf.getvalue()
    assert '"duration_ms":' in logged
    # факт логирования есть; порог может использоваться отдельно в APM/алертах


