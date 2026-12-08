import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from src.core.api import auth
from src.core.app import create_app
from src.core.db import session_scope
from src.core.repositories.password_resets import PasswordResetsRepository
from src.core.repositories.users import UsersRepository


PASSWORD = "example-password"
NEW_PASSWORD = "another-password"
LEGACY_SALT = "test-legacy-salt"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "otp+password")
    monkeypatch.setenv("AUTH_PW_SALT", LEGACY_SALT)
    monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
    monkeypatch.setattr(auth, "_send_otp_email_sync", lambda *args: None)
    return TestClient(create_app())


def _new_email():
    return f"{uuid4().hex}@example.com"


def _stored_hash(email):
    with session_scope() as session:
        return UsersRepository(session).get_by_email(email)["password_hash"]


def _assert_argon2id(stored_hash, password):
    assert stored_hash.startswith("$argon2id$")
    assert PasswordHasher().verify(stored_hash, password)


def _login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _assert_invalid_credentials(response):
    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "http_error"
    assert error["message"] == "invalid_credentials"
    assert isinstance(error["trace_id"], str)


def test_legacy_password_upgrades_only_after_successful_login(client, monkeypatch):
    email = _new_email()
    legacy_hash = hashlib.sha256(f"{LEGACY_SALT}:{PASSWORD}".encode()).hexdigest()
    with session_scope() as session:
        UsersRepository(session).create(email, legacy_hash)

    response = _login(client, email, NEW_PASSWORD)
    _assert_invalid_credentials(response)
    assert _stored_hash(email) == legacy_hash

    response = _login(client, email, PASSWORD)
    assert response.status_code == 200
    assert response.json()["access_token"]
    upgraded_hash = _stored_hash(email)
    _assert_argon2id(upgraded_hash, PASSWORD)

    monkeypatch.delenv("AUTH_PW_SALT")
    assert _login(client, email, PASSWORD).status_code == 200
    assert _login(client, email, NEW_PASSWORD).status_code == 401
    assert _stored_hash(email) == upgraded_hash


def test_registration_uses_individual_salts(client):
    salts = set()
    for _ in range(2):
        email = _new_email()
        response = client.post(
            "/api/v1/auth/register", json={"email": email, "password": PASSWORD}
        )
        assert response.status_code == 200
        stored_hash = _stored_hash(email)
        _assert_argon2id(stored_hash, PASSWORD)
        salts.add(stored_hash.split("$")[4])

    assert len(salts) == 2


def test_otp_only_account_can_set_password(client, monkeypatch):
    email = _new_email()
    monkeypatch.setenv("AUTH_MODE", "otp")
    response = client.post(
        "/api/v1/auth/register", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 202
    assert _stored_hash(email) is None
    assert _login(client, email, PASSWORD).status_code == 401

    response = client.post(
        "/api/v1/auth/login", json={"email": email, "otp_code": response.json()["code"]}
    )
    assert response.status_code == 200
    assert _stored_hash(email) is None

    monkeypatch.setenv("AUTH_MODE", "otp+password")
    response = client.post(
        "/api/v1/auth/signup", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200
    assert _stored_hash(email) is None

    monkeypatch.setattr(auth.secrets, "randbelow", lambda _: 1234)
    assert client.post("/api/v1/auth/reset/request", json={"email": email}).status_code == 200
    confirmed = client.post(
        "/api/v1/auth/reset/confirm", json={"email": email, "code": "1234", "new_password": PASSWORD}
    )
    assert confirmed.json() == {"status": "ok"}
    _assert_argon2id(_stored_hash(email), PASSWORD)
    assert _login(client, email, PASSWORD).status_code == 200


def test_reset_replaces_legacy_password_with_argon2id(client):
    email = _new_email()
    legacy_hash = hashlib.sha256(f"{LEGACY_SALT}:{PASSWORD}".encode()).hexdigest()
    with session_scope() as session:
        user_id = UsersRepository(session).create(email, legacy_hash)
        PasswordResetsRepository(session).create(
            user_id, "1234", datetime.now(timezone.utc) + timedelta(minutes=5)
        )

    response = client.post(
        "/api/v1/auth/reset/confirm",
        json={"email": email, "code": "1234", "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    _assert_argon2id(_stored_hash(email), NEW_PASSWORD)
    assert _login(client, email, PASSWORD).status_code == 401
    assert _login(client, email, NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize("stored_hash", ["", "$argon2id$malformed", "outdated-format"])
def test_unverifiable_hash_is_preserved(client, stored_hash):
    email = _new_email()
    with session_scope() as session:
        UsersRepository(session).create(email, stored_hash)

    response = _login(client, email, PASSWORD)
    _assert_invalid_credentials(response)
    assert _stored_hash(email) == stored_hash
