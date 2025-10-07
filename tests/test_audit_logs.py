from fastapi.testclient import TestClient

from fastapi import FastAPI
from src.core.logging import TraceLoggingMiddleware
from src.core.api.health import router as health_router


def build_app():
    app = FastAPI()
    app.include_router(health_router)
    app.add_middleware(TraceLoggingMiddleware)
    return app


client = TestClient(build_app())


def test_audit_log_written(monkeypatch):
    monkeypatch.setenv("AUDIT_TO_DB", "1")
    r = client.get("/healthz")
    assert r.status_code == 200

    # проверим, что запись появилась
    from src.core.db import session_scope
    from sqlalchemy import Table, MetaData, select

    with session_scope() as s:
        t = Table("audit_logs", MetaData(), autoload_with=s.bind)
        rows = s.execute(select(t).order_by(t.c.created_at.desc()).limit(1)).mappings().all()
        assert rows
        row = rows[0]
        assert row["message"] == "request"
        assert row["path"] == "/healthz"


