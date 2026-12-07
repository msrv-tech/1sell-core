from contextlib import contextmanager
from unittest.mock import Mock

from fastapi import APIRouter
from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families
from sqlalchemy.exc import OperationalError

from src.core.api import health
from src.core.app import create_app


client = TestClient(create_app())


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json().get("status") == "ok"


def test_readyz():
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json() == {"ready": True}


def test_readyz_when_database_unavailable(monkeypatch):
    session = Mock()
    session.execute.side_effect = OperationalError(
        "SELECT 1", None, OSError("database unavailable")
    )

    @contextmanager
    def failing_session_scope():
        yield session

    monkeypatch.setattr(health, "session_scope", failing_session_scope)

    r = client.get("/readyz")
    assert r.status_code == 503
    assert r.json() == {"ready": False}
    session.execute.assert_called_once()

    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    session.execute.assert_called_once()


def test_readyz_openapi_documents_service_unavailable():
    responses = client.get("/openapi.json").json()["paths"]["/readyz"]["get"]["responses"]
    assert "503" in responses


def test_metrics():
    r = client.get("/metrics")
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("text/plain")


def test_http_metrics_use_route_templates():
    app = create_app()
    router = APIRouter()

    @router.get("/orders/{order_ref}")
    def order(order_ref: str):
        raise RuntimeError("private-order-content")

    app.include_router(router, prefix="/metrics-test")
    client = TestClient(app, raise_server_exceptions=False)
    for order_ref in ("private-order-one", "private-order-two"):
        assert client.get(f"/metrics-test/orders/{order_ref}?token=private-query").status_code == 500
    assert client.get("/private-unknown?token=private-query").status_code == 404

    output = client.get("/metrics").text
    assert "private-" not in output
    samples = {
        (sample.name, frozenset(sample.labels.items())): sample.value
        for metric in text_string_to_metric_families(output)
        for sample in metric.samples
    }
    labels = {"path": "/metrics-test/orders/{order_ref}", "method": "GET"}
    assert samples["http_requests_total", frozenset({**labels, "status": "500"}.items())] == 2
    assert samples["http_request_errors_total", frozenset(labels.items())] == 2
    assert samples["http_request_latency_seconds_count", frozenset(labels.items())] == 2
    assert samples["http_requests_total", frozenset({
        "path": "unmatched", "method": "GET", "status": "404",
    }.items())] >= 1
