from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_vk_start_and_dev_callback(monkeypatch):
    r = client.get("/api/v1/auth/vk/start")
    assert r.status_code == 200
    assert "auth_url" in r.json()

    monkeypatch.setenv("DEV_VK_EMAIL", "devvk@example.com")
    r2 = client.get("/api/v1/auth/vk/callback", params={"code": "dev"})
    assert r2.status_code == 200
    assert r2.json().get("email") == "devvk@example.com"


