from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.api.orders_list import _set_orders_for_tests


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def test_orders_cursor_pagination():
    now = datetime.now(timezone.utc)
    orders = [
        {"id": f"o{i}", "updated_at": iso(now + timedelta(seconds=i)), "status": "new", "channel": "web"}
        for i in range(10)
    ]
    _set_orders_for_tests(orders)

    r1 = client.get("/api/v1/orders", params={"limit": 3})
    assert r1.status_code == 200
    assert len(r1.json()) == 3
    cursor = r1.headers.get("X-Next-Cursor")
    assert cursor
    r2 = client.get("/api/v1/orders", params={"limit": 3, "cursor": cursor})
    assert r2.status_code == 200
    assert len(r2.json()) == 3
    assert r2.json()[0]["id"] == "o3"


