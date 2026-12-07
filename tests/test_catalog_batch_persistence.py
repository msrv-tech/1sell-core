from uuid import uuid4

from fastapi.testclient import TestClient

from src.core.app import create_app


def test_batch_persists_products_for_public_catalog():
    marker = uuid4().hex
    external_id = f"import-{marker}"
    original_title = f"Original {marker}"
    updated_title = f"Updated {marker}"
    other_title = f"Other {marker}"
    tenant = {"X-Tenant-Id": f"shop-{marker}"}
    batch = {**tenant, "Idempotency-Key": marker}
    payload = [
        {"external_id": external_id, "id": marker, "title": original_title},
        {"external_id": f"invalid-{marker}", "title": "x" * 257},
        {"external_id": f"second-{marker}", "title": f"Second {marker}"},
    ]

    with TestClient(create_app()) as client:
        response = client.post("/api/v1/products:batch", headers=batch, json=payload)
        assert response.status_code == 200
        result = response.json()
        assert (result["succeeded"], result["failed"]) == (2, 1)
        assert result["errors"][0]["index"] == 1

    with TestClient(create_app()) as client:
        response = client.get("/api/v1/catalog/products", headers=tenant, params={"q": marker})
        assert response.status_code == 200
        imported = {row["external_id"]: row for row in response.json()}
        assert imported.keys() == {external_id, f"second-{marker}"}
        first = imported[external_id]
        assert first["title"] == original_title
        assert first["id"] == marker

        response = client.post("/api/v1/products:batch", headers=tenant, json=[
            {"external_id": external_id, "title": updated_title, "id": "ignored"},
        ])
        assert response.status_code == 200
        assert response.json()["succeeded"] == 1

        response = client.post("/api/v1/products:batch", headers=batch, json=payload)
        assert response.status_code == 200
        assert response.json() == result

        other_tenant = {"X-Tenant-Id": f"other-{marker}"}
        response = client.post(
            "/api/v1/products:batch",
            headers={**other_tenant, "Idempotency-Key": marker},
            json=[{"external_id": external_id, "title": other_title}],
        )
        assert response.status_code == 200
        assert response.json()["succeeded"] == 1

    with TestClient(create_app()) as client:
        response = client.get("/api/v1/catalog/products", headers=tenant, params={"q": marker})
        assert response.status_code == 200
        imported = response.json()
        assert len(imported) == 2
        product = next(row for row in imported if row["external_id"] == external_id)
        assert product["title"] == updated_title
        assert product["id"] == first["id"]

        response = client.get("/api/v1/catalog/products", headers=other_tenant, params={"q": marker})
        assert response.status_code == 200
        other_products = response.json()
        assert len(other_products) == 1
        assert other_products[0]["external_id"] == external_id
        assert other_products[0]["title"] == other_title
        assert other_products[0]["id"] != first["id"]
