from sqlalchemy import MetaData, Table, select
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope


client = TestClient(create_app())


def test_signup_enqueues_localized_email(monkeypatch):
    # ru локаль
    r = client.post("/api/v1/auth/signup", json={"email": "loc@example.com", "password": "p"}, headers={"Accept-Language": "ru"})
    assert r.status_code == 200
    with session_scope() as s:
        t = Table("email_outbox", MetaData(), autoload_with=s.bind)
        rows = s.execute(select(t).order_by(t.c.created_at.desc()).limit(1)).mappings().all()
        assert rows
        last = rows[0]
        assert last["to_email"] == "loc@example.com"
        assert last["locale"].startswith("ru")
        assert "код" in last["body"]


