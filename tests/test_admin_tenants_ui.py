from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_tenants_flow():
    r = client.get("/admin/tenants")
    assert r.status_code == 200
    assert "Tenants" in r.text

    # создать тенанта
    r2 = client.post("/admin/tenants/create", data={"id": "T1", "name": "Tenant One"})
    assert r2.status_code in (200, 303)

    r3 = client.get("/admin/tenants")
    assert "T1" in r3.text


