from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_keys_ui():
    r = client.get("/admin/keys")
    assert r.status_code == 200
    assert "API Keys" in r.text


def test_admin_audit_ui():
    r = client.get("/admin/audit")
    assert r.status_code == 200
    assert "Audit Logs" in r.text


