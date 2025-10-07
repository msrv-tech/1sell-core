import io
import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.logging import TraceLoggingMiddleware, setup_json_logging


def build_app():
    app = FastAPI()

    @app.get("/ping")
    def ping():  # noqa: ANN201 - FastAPI infers
        return {"pong": True}

    app.add_middleware(TraceLoggingMiddleware)
    return app


def test_json_logging_with_trace_id():
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    setup_json_logging(handler)

    app = build_app()
    client = TestClient(app)
    r = client.get("/ping", headers={"X-Request-Id": "abc-123"})
    assert r.status_code == 200
    assert r.headers.get("X-Request-Id") == "abc-123"

    # Находим запись нашего HTTP-логгера среди строк буфера
    found = None
    for line in reversed(buf.getvalue().splitlines()):
        try:
            data = json.loads(line)
        except Exception:
            continue
        if data.get("path") == "/ping":
            found = data
            break
    assert found is not None, "app.http log entry not found"
    assert found.get("trace_id") == "abc-123"
    assert found.get("status") == 200
    assert "duration_ms" in found
    assert "client_ip" in found
    assert "user_agent" in found


