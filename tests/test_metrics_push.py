from unittest.mock import patch

from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_metrics_push_calls_pushgateway(monkeypatch):
    monkeypatch.setenv("PUSHGATEWAY_URL", "http://pgw:9091")
    with patch("prometheus_client.exposition.push_to_gateway") as mocked:
        r = client.post("/internal/metrics/push")
        assert r.status_code == 200
        mocked.assert_called()


