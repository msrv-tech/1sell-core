from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.core.api import internal_api_keys
from src.core.app import create_app


client = TestClient(create_app())


def test_internal_create_list_disable(monkeypatch):
    token = "test-api-keys-token"
    monkeypatch.setenv("INTERNAL_API_KEYS_TOKEN", token)
    # unauthorized
    r = client.get("/internal/api-keys")
    assert r.status_code == 401

    headers = {"X-Internal-Token": token}
    r = client.post("/internal/api-keys", params={"role": "write"}, headers=headers)
    assert r.status_code == 200
    key = r.json()["key"]

    r = client.get("/internal/api-keys", headers=headers)
    assert r.status_code == 200
    assert any(k["key"] == key for k in r.json())

    r = client.patch(f"/internal/api-keys/{key}/disable", headers=headers)
    assert r.status_code == 200


def test_internal_rejects_unconfigured_token(monkeypatch):
    monkeypatch.delenv("INTERNAL_API_KEYS_TOKEN", raising=False)
    session_scope = Mock(side_effect=AssertionError("unexpected database access"))
    monkeypatch.setattr(internal_api_keys, "session_scope", session_scope)
    with pytest.raises(HTTPException) as rejection:
        internal_api_keys._require_internal("dev-internal")
    assert rejection.value.status_code == 401
    session_scope.assert_not_called()

