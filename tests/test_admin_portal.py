from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_portal_available():
    r = client.get("/admin")
    assert r.status_code == 200
    assert "Admin portal" in r.text


