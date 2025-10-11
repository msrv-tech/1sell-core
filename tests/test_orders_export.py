from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def seed_orders(n: int = 5):
    now = datetime.now(timezone.utc)
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        ti = Table("order_items", md, autoload_with=s.bind)
        s.execute(ti.delete().where(ti.c.order_id.like("o%")))
        s.execute(t.delete().where(t.c.id.like("o%")))
        for i in range(n):
            s.execute(
                t.insert().values(
                    id=f"o{i}", status="new", channel="web", updated_at=now + timedelta(seconds=i), tenant_id="default"
                )
            )


def test_export_json_with_cursor():
    seed_orders(6)
    r1 = client.get("/api/v1/orders/export", params={"format": "json", "limit": 3}, headers={"X-Tenant-Id": "default"})
    assert r1.status_code == 200
    assert len(r1.json()) == 3
    cursor = r1.headers.get("X-Next-Cursor")
    assert cursor
    r2 = client.get("/api/v1/orders/export", params={"format": "json", "limit": 3, "cursor": cursor}, headers={"X-Tenant-Id": "default"})
    assert r2.status_code == 200
    assert len(r2.json()) == 3


def test_export_csv():
    seed_orders(2)
    r = client.get("/api/v1/orders/export", params={"format": "csv", "limit": 2}, headers={"X-Tenant-Id": "default"})
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("text/csv")
    text = r.text.strip().splitlines()
    assert text[0] == "id,status,channel,updated_at"
    assert len(text) == 3  # header + 2 rows


