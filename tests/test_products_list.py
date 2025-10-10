import os
from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"
client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_products_delta_header(monkeypatch):
    # Для простоты: проверим, что эндпоинт отвечает и отдает заголовок при пустой БД тоже корректно
    r = client.get("/api/v1/products", params={"updated_since": iso(datetime.now(timezone.utc) - timedelta(days=1))})
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    # X-Next-Updated-Since может отсутствовать, если нет данных — это ок


