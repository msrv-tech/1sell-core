from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.api.orders_list import _set_orders_for_tests


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def seed_orders(n: int = 3):
    now = datetime.now(timezone.utc)
    orders = [
        {"id": f"o{i}", "status": "new", "channel": "web", "updated_at": iso(now + timedelta(seconds=i))}
        for i in range(n)
    ]
    _set_orders_for_tests(orders)


def test_export_background_flow():
    seed_orders(4)
    r = client.post("/api/v1/orders/export:enqueue", params={"result_format": "json", "limit": 3})
    assert r.status_code == 200
    export_id = r.json()["export_id"]

    # Сразу доступен результат (воркер вызван синхронно)
    r2 = client.get(f"/api/v1/internal/exports/{export_id}")
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("application/json")


