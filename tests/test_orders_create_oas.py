import uuid
from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_orders_conflict_error_shape():
    # используем существующий офер из демо данных
    order_id = f"o-{uuid.uuid4().hex[:6]}"
    payload = {
        "id": order_id,
        "status": "new",
        "items": [{"offer_id": "KT001-104", "qty": 1, "price": 899.0}],
    }
    r1 = client.post("/api/v1/orders", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/orders", json=payload)
    assert r2.status_code == 409
    body = r2.json()
    assert "error" in body
    assert body["error"]["code"] == "http_error"
    assert body["error"]["message"]


