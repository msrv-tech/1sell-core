from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_admin_webhooks_debug_page_and_sign():
    r = client.get("/admin/webhooks")
    assert r.status_code == 200
    assert "Webhooks Debug" in r.text

    r2 = client.get("/admin/webhooks", params={"channel": "orders.status_changed", "payload": "{}"})
    assert r2.status_code == 200
    assert "Signature:" in r2.text
