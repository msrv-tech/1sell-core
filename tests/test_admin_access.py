import re
from contextlib import contextmanager
from unittest.mock import Mock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from src.core import admin
from src.core.app import create_app


pytestmark = pytest.mark.asyncio


@pytest.fixture
async def operator_client(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("CORE_OPERATOR_PASSWORD", raising=False)
    monkeypatch.setenv("API_KEYS", "integration-key:readwrite")
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://testserver") as client:
        yield client


async def test_panel_closed_by_default(operator_client, monkeypatch):
    monkeypatch.delenv("ENV")
    for route in admin.router.routes:
        for method in route.methods:
            response = await operator_client.request(method, route.path)
            assert response.status_code == 404, (method, route.path)


async def test_panel_requires_operator_credentials(operator_client, monkeypatch):
    monkeypatch.setenv("CORE_OPERATOR_PASSWORD", "operator-secret")
    for route in admin.router.routes:
        for method in route.methods:
            response = await operator_client.request(
                method, route.path, headers={"Authorization": "Bearer integration-key"}
            )
            assert response.status_code == 401, (method, route.path)
            assert response.headers["WWW-Authenticate"] == 'Basic realm="Core operator"'

    for auth in (("reader", "operator-secret"), ("operator", "integration-key")):
        assert (await operator_client.get("/admin", auth=auth)).status_code == 401

    response = await operator_client.get("/admin", auth=("operator", "operator-secret"))
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


@pytest.fixture
def admin_repositories(monkeypatch):
    session = Mock()
    keys = Mock()
    keys.list_all.return_value = [{"key": "stored-integration-secret", "role": "readwrite", "enabled": True}]
    tenants = Mock()
    tenants.list_all.return_value = []

    @contextmanager
    def session_scope():
        yield session

    monkeypatch.setattr(admin, "session_scope", session_scope)
    monkeypatch.setattr(admin, "ApiKeysRepository", lambda _: keys)
    monkeypatch.setattr(admin, "TenantsRepository", lambda _: tenants)
    return keys, tenants


async def test_debug_tools_require_explicit_demo(operator_client, monkeypatch, admin_repositories):
    monkeypatch.setenv("CORE_OPERATOR_PASSWORD", "operator-secret")
    monkeypatch.setenv("WEBHOOK_SECRET", "test-signing-secret")
    auth = ("operator", "operator-secret")
    assert "/admin/webhooks" not in (await operator_client.get("/admin", auth=auth)).text
    assert (await operator_client.get("/admin/webhooks?channel=orders&payload={}", auth=auth)).status_code == 404
    assert "stored-integration-secret" not in (await operator_client.get("/admin/keys", auth=auth)).text

    monkeypatch.setenv("ENV", "dev")
    assert "/admin/webhooks" in (await operator_client.get("/admin")).text
    response = await operator_client.get("/admin/webhooks", params={"channel": "orders", "payload": "{}"})
    assert response.status_code == 200
    assert re.search(r"Signature: <code>[a-f0-9]{64}</code>", response.text)
    assert "stored-integration-secret" in (await operator_client.get("/admin/keys")).text


async def test_operator_forms_require_csrf(operator_client, monkeypatch, admin_repositories):
    keys, tenants = admin_repositories
    monkeypatch.setenv("CORE_OPERATOR_PASSWORD", "operator-secret")
    auth = ("operator", "operator-secret")
    page = await operator_client.get("/admin/keys", auth=auth)
    token = re.search(r"name='csrf_token' value='([^']+)'", page.text)[1]
    reference = re.search(r"name='key' value='([^']+)'", page.text)[1]
    for path, data in (
        ("/admin/keys/create", {"role": "read"}),
        ("/admin/keys/disable", {"key": reference}),
        ("/admin/tenants/create", {"id": "T1", "name": "Tenant One"}),
        ("/admin/tenants/state", {"tenant_id": "T1", "enabled": "false"}),
    ):
        response = await operator_client.post(
            path, data=data, auth=auth, headers={"Origin": "https://other.invalid"}
        )
        assert response.status_code == 403
    keys.create.assert_not_called()
    keys.set_enabled.assert_not_called()
    tenants.create.assert_not_called()
    tenants.set_enabled.assert_not_called()

    response = await operator_client.post(
        "/admin/keys/disable",
        data={"key": reference, "csrf_token": token},
        auth=auth,
        follow_redirects=False,
    )
    assert response.status_code == 303
    keys.set_enabled.assert_called_once_with("stored-integration-secret", False)


async def test_operator_can_change_tenant_state(operator_client, monkeypatch, admin_repositories):
    _, tenants = admin_repositories
    monkeypatch.setenv("CORE_OPERATOR_PASSWORD", "operator-secret")
    auth = ("operator", "operator-secret")
    tenants.list_all.return_value = [{"id": "shop-a", "name": "Shop A", "enabled": True}]
    tenants.set_enabled.side_effect = [1, 1, 0]
    page = await operator_client.get("/admin/tenants", auth=auth)
    assert "action='/admin/tenants/state'" in page.text
    assert "<button>Disable</button>" in page.text
    token = re.search(r"name='csrf_token' value='([^']+)'", page.text)[1]
    for tenant, enabled, status in (
        ("shop-a", "false", 303), ("shop-a", "true", 303), ("unknown", "false", 404)
    ):
        response = await operator_client.post(
            "/admin/tenants/state", auth=auth, follow_redirects=False,
            data={"tenant_id": tenant, "enabled": enabled, "csrf_token": token},
        )
        assert response.status_code == status
    assert [entry.args for entry in tenants.set_enabled.call_args_list] == [
        ("shop-a", False), ("shop-a", True), ("unknown", False),
    ]


async def test_tenant_state_controls_storefront_availability(operator_client, monkeypatch):
    tenant_id = f"operator-shop-{uuid4().hex[:12]}"
    host = tenant_id + ".example.test"
    monkeypatch.setenv("CORE_OPERATOR_PASSWORD", "operator-secret")
    monkeypatch.setenv("INTEGRATION_ACCESS_MODE", "saas")
    monkeypatch.setenv("SAAS_VERIFIED_DOMAINS", f'{{"{host}":"{tenant_id}"}}')
    auth = ("operator", "operator-secret")
    page = await operator_client.get("/admin/tenants", auth=auth)
    token = re.search(r"name='csrf_token' value='([^']+)'", page.text)[1]
    response = await operator_client.post(
        "/admin/tenants/create", auth=auth, follow_redirects=False,
        data={"id": tenant_id, "name": "Operator test shop", "csrf_token": token},
    )
    assert response.status_code == 303

    for enabled, expected in (("true", 200), ("false", 404), ("true", 200)):
        response = await operator_client.post(
            "/admin/tenants/state", auth=auth, follow_redirects=False,
            data={"tenant_id": tenant_id, "enabled": enabled, "csrf_token": token},
        )
        assert response.status_code == 303
        response = await operator_client.get("/api/v1/catalog/products", headers={"Host": host})
        assert response.status_code == expected
