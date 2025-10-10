from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_audit_filters_and_report():
    r = client.get("/admin/audit")
    assert r.status_code == 200
    assert "Audit Logs" in r.text

    r2 = client.get("/admin/audit", params={"status": 200})
    assert r2.status_code == 200

    r3 = client.get("/admin/audit/report")
    assert r3.status_code == 200
    assert "Audit Report" in r3.text


