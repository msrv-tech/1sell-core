from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table


client = TestClient(create_app())


def iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def seed_orders(tenant: str, ids: list[str]):
    md = MetaData()
    with session_scope() as s:
        t = Table("orders", md, autoload_with=s.bind)
        for oid in ids:
            # upsert-like: удаляем перед вставкой, чтобы тест был идемпотентен
            s.execute(t.delete().where(t.c.id == oid))
            s.execute(t.insert().values(id=oid, status="new", channel="web", updated_at=datetime.now(timezone.utc), tenant_id=tenant))


def test_rls_isolation_for_orders_db(monkeypatch):
    # Включаем источник из БД только для этого теста
    monkeypatch.setenv("ORDERS_SOURCE", "db")
    # Заполняем данные для двух арендаторов
    seed_orders("A", ["a1", "a2"])
    seed_orders("B", ["b1"]) 

    # Тенант A видит только свои
    rA = client.get("/api/v1/orders", headers={"X-Tenant-Id": "A"})
    assert rA.status_code == 200
    idsA = {o["id"] for o in rA.json()}
    assert idsA == {"a1", "a2"}

    # Тенант B — свои
    rB = client.get("/api/v1/orders", headers={"X-Tenant-Id": "B"})
    assert rB.status_code == 200
    idsB = {o["id"] for o in rB.json()}
    assert idsB == {"b1"}


