from fastapi.testclient import TestClient

from src.core.api.products_batch import app


client = TestClient(app)


def test_security_headers_present():
    r = client.get("/admin")
    assert r.status_code == 200
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("Referrer-Policy") == "no-referrer"
    assert r.headers.get("Content-Security-Policy") is not None
    assert r.headers.get("Permissions-Policy") is not None


