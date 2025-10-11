from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def seed_orders(n: int = 3):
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


def test_export_background_flow():
    seed_orders(4)
    r = client.post("/api/v1/orders/export:enqueue", params={"result_format": "json", "limit": 3})
    assert r.status_code == 200
    export_id = r.json()["export_id"]

    # Сразу доступен результат (воркер вызван синхронно)
    r2 = client.get(f"/api/v1/internal/exports/{export_id}")
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("application/json")


