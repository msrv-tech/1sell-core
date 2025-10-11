from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def test_orders_cursor_pagination():
    now = datetime.now(timezone.utc)
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        ti = Table("order_items", md, autoload_with=s.bind)
        s.execute(ti.delete().where(ti.c.order_id.like("t3-%")))
        s.execute(t.delete().where(t.c.id.like("t3-%")))
        for i in range(10):
            s.execute(
                t.insert().values(
                    id=f"t3-o{i}", status="new", channel="web", updated_at=now + timedelta(seconds=i), tenant_id="T3"
                )
            )

    r1 = client.get("/api/v1/orders", params={"limit": 3}, headers={"X-Tenant-Id": "T3"})
    assert r1.status_code == 200
    assert len(r1.json()) == 3
    cursor = r1.headers.get("X-Next-Cursor")
    assert cursor
    r2 = client.get("/api/v1/orders", params={"limit": 3, "cursor": cursor}, headers={"X-Tenant-Id": "T3"})
    assert r2.status_code == 200
    assert len(r2.json()) == 3
    assert r2.json()[0]["id"] == "t3-o3"


