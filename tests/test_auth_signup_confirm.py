from fastapi.testclient import TestClient
from uuid import uuid4

from src.core.app import create_app
from src.core.db import session_scope
from src.core.repositories.users import UsersRepository


client = TestClient(create_app())


def test_signup_and_confirm(monkeypatch):
    monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
    email = "user@example.com"
    r = client.post("/api/v1/auth/signup", json={"email": email, "password": "secret"})
    assert r.status_code == 200
    code = r.json().get("code")
    assert code
    r2 = client.post("/api/v1/auth/confirm", json={"email": email, "code": code})
    assert r2.status_code == 200
    assert r2.json().get("status") == "confirmed"


def test_signup_does_not_change_existing_password(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "password")
    email = f"signup-existing-{uuid4().hex}@example.com"
    assert client.post("/api/v1/auth/register", json={"email": email, "password": "OriginalPass123"}).status_code == 200
    with session_scope() as session:
        before = UsersRepository(session).get_by_email(email)
    response = client.post("/api/v1/auth/signup", json={"email": email, "password": "DifferentPass123"})
    assert response.status_code == 200
    with session_scope() as session:
        after = UsersRepository(session).get_by_email(email)
    assert after["password_hash"] == before["password_hash"]
