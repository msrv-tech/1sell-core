from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.api.orders_list import _set_orders_for_tests


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def test_orders_delta_and_header():
    now = datetime.now(timezone.utc)
    orders = [
        {"id": "o1", "updated_at": iso(now - timedelta(minutes=10)), "status": "new", "channel": "web"},
        {"id": "o2", "updated_at": iso(now - timedelta(minutes=5)), "status": "paid", "channel": "web"},
        {"id": "o3", "updated_at": iso(now - timedelta(minutes=1)), "status": "paid", "channel": "mkp"},
    ]
    _set_orders_for_tests(orders)

    r = client.get("/api/v1/orders", params={"updated_since": orders[0]["updated_at"]})
    assert r.status_code == 200
    data = r.json()
    assert [o["id"] for o in data] == ["o2", "o3"]
    assert r.headers.get("X-Next-Updated-Since") == orders[2]["updated_at"]


def test_orders_filters_and_pagination():
    now = datetime.now(timezone.utc)
    orders = [
        {"id": f"o{i}", "updated_at": iso(now + timedelta(seconds=i)), "status": "paid" if i % 2 else "new", "channel": "web"}
        for i in range(20)
    ]
    _set_orders_for_tests(orders)

    r1 = client.get("/api/v1/orders", params={"status": "paid", "limit": 5})
    assert r1.status_code == 200
    page1 = r1.json()
    assert len(page1) == 5
    assert all(o["status"] == "paid" for o in page1)


