from fastapi.testclient import TestClient

from src.core.api.products_batch import app


client = TestClient(app)


def test_admin_portal_available():
    r = client.get("/admin")
    assert r.status_code == 200
    assert "Admin portal" in r.text


