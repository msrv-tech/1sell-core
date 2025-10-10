from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_google_start_and_dev_callback(monkeypatch):
    r = client.get("/api/v1/auth/google/start")
    assert r.status_code == 200
    assert "auth_url" in r.json()

    monkeypatch.setenv("DEV_GOOGLE_EMAIL", "dev@example.com")
    r2 = client.get("/api/v1/auth/google/callback", params={"code": "dev"})
    assert r2.status_code == 200
    assert r2.json().get("email") == "dev@example.com"


