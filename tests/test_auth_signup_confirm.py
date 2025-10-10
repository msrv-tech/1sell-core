import os
from fastapi.testclient import TestClient

from src.core.app import create_app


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


