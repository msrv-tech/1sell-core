from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_audit_export_csv():
    r = client.get("/admin/audit/export")
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("text/csv")
    assert "time,level,status,path,trace_id" in r.text.splitlines()[0]


