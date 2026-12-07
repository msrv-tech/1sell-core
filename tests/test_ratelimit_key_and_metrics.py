from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from src.core.app import create_app


client = TestClient(create_app())


def test_key_specific_limit_and_metrics(monkeypatch):
    # Жёсткий лимит по ключу
    monkeypatch.setenv("KEY_LIMITS", '{"k1": {"rps": 0, "burst": 1}}')
    payload = [{"external_id": "p", "title": "P"}]
    headers = {"Authorization": "Bearer k1", "X-Tenant-Id": "synthetic-tenant"}

    statuses = [client.post("/api/v1/products:batch", json=payload, headers=headers).status_code for _ in range(3)]
    assert any(s == 429 for s in statuses)

    # метрики
    metrics = text_string_to_metric_families(client.get("/metrics").text)
    samples = [sample for metric in metrics if metric.name == "rate_limit_rejections" for sample in metric.samples]
    assert any(
        sample.name == "rate_limit_rejections_total" and sample.labels == {"scope": "api_key"}
        for sample in samples
    )
    assert all(sample.labels.keys() == {"scope"} for sample in samples)
    assert all(
        "k1" not in sample.labels.values() and headers["X-Tenant-Id"] not in sample.labels.values()
        for sample in samples
    )


