from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.api.orders_list import _set_orders_for_tests


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def seed_orders(n: int = 5):
    now = datetime.now(timezone.utc)
    orders = [
        {"id": f"o{i}", "status": "new", "channel": "web", "updated_at": iso(now + timedelta(seconds=i))}
        for i in range(n)
    ]
    _set_orders_for_tests(orders)


def test_export_json_with_cursor():
    seed_orders(6)
    r1 = client.get("/api/v1/orders/export", params={"format": "json", "limit": 3})
    assert r1.status_code == 200
    assert len(r1.json()) == 3
    cursor = r1.headers.get("X-Next-Cursor")
    assert cursor
    r2 = client.get("/api/v1/orders/export", params={"format": "json", "limit": 3, "cursor": cursor})
    assert r2.status_code == 200
    assert len(r2.json()) == 3


def test_export_csv():
    seed_orders(2)
    r = client.get("/api/v1/orders/export", params={"format": "csv", "limit": 2})
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("text/csv")
    text = r.text.strip().splitlines()
    assert text[0] == "id,status,channel,updated_at"
    assert len(text) == 3  # header + 2 rows


