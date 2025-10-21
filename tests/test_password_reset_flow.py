import re
from sqlalchemy import MetaData, Table, select
from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_password_reset_flow():
    email = "reset@example.com"
    # create user
    r1 = client.post("/api/v1/auth/signup", json={"email": email, "password": "old"})
    assert r1.status_code == 200
    # start reset
    r2 = client.post("/api/v1/auth/password/reset/start", json={"email": email})
    assert r2.status_code == 200
    # Достаём код из email_outbox
    from src.core.db import session_scope as _scope

    with _scope() as s:
        t = Table("email_outbox", MetaData(), autoload_with=s.bind)
        row = (
            s.execute(select(t).order_by(t.c.created_at.desc()).limit(1))
            .mappings()
            .first()
        )
        assert row
        m = re.search(r"([0-9a-f]{6})", row["body"])
        assert m
        code = m.group(1)
    # confirm reset
    r4 = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"email": email, "code": code, "new_password": "newpass"},
    )
    assert r4.status_code == 200
    # login with new password
    r5 = client.post("/api/v1/auth/login", json={"email": email, "password": "newpass"})
    assert r5.status_code == 200
