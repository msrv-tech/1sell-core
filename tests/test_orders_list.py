from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def test_orders_delta_and_header():
    now = datetime.now(timezone.utc)
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        ti = Table("order_items", md, autoload_with=s.bind)
        # используем отдельный префикс и отдельного арендатора
        ids = ["t1-o1", "t1-o2", "t1-o3"]
        s.execute(ti.delete().where(ti.c.order_id.in_(ids)))
        s.execute(t.delete().where(t.c.id.in_(ids)))
        s.execute(t.insert().values(id="t1-o1", status="new", channel="web", updated_at=now - timedelta(minutes=10), tenant_id="T1", user_id="u1"))
        s.execute(t.insert().values(id="t1-o2", status="paid", channel="web", updated_at=now - timedelta(minutes=5), tenant_id="T1", user_id="u1"))
        s.execute(t.insert().values(id="t1-o3", status="paid", channel="mkp", updated_at=now - timedelta(minutes=1), tenant_id="T1", user_id="u2"))

    r = client.get("/api/v1/orders", params={"updated_since": iso(now - timedelta(minutes=10))}, headers={"X-Tenant-Id": "T1"})
    assert r.status_code == 200
    data = r.json()
    assert [o["id"] for o in data] == ["t1-o2", "t1-o3"]
    assert r.headers.get("X-Next-Updated-Since") == iso(now - timedelta(minutes=1))


def test_orders_filters_and_pagination():
    now = datetime.now(timezone.utc)
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        ti = Table("order_items", md, autoload_with=s.bind)
        # используем изолированный префикс t2-
        s.execute(ti.delete().where(ti.c.order_id.like("t2-%")))
        s.execute(t.delete().where(t.c.id.like("t2-%")))
        for i in range(20):
            s.execute(
                t.insert().values(
                    id=f"t2-o{i}",
                    status="paid" if i % 2 else "new",
                    channel="web",
                    updated_at=now + timedelta(seconds=i),
                    tenant_id="T2",
                )
            )

    r1 = client.get("/api/v1/orders", params={"status": "paid", "limit": 5}, headers={"X-Tenant-Id": "T2"})
    assert r1.status_code == 200
    page1 = r1.json()
    assert len(page1) == 5
    assert all(o["status"] == "paid" for o in page1)

    # Фильтр по user_id и датам
    r2 = client.get(
        "/api/v1/orders",
        params={
            "user_id": "u1",
            "date_from": iso(now - timedelta(minutes=6)),
            "date_to": iso(now + timedelta(minutes=1)),
            "limit": 50,
        },
        headers={"X-Tenant-Id": "T1"},
    )
    assert r2.status_code == 200
    ids = [o["id"] for o in r2.json()]
    assert ids == ["t1-o2"]


