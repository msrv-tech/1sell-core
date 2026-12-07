import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


@pytest.mark.parametrize(
    ("env", "enabled"),
    [("test", True), ("dev", True), ("production", False), (None, False)],
)
def test_demo_oauth_route_registration_and_auth_config(monkeypatch, env, enabled):
    if env is None:
        monkeypatch.delenv("ENV", raising=False)
    else:
        monkeypatch.setenv("ENV", env)
    monkeypatch.setenv("OAUTH_PROVIDERS", "google,vk")
    monkeypatch.setenv("AUTH_MODE", "otp+password")

    app = create_app()
    oauth_paths = {
        f"/api/v1/auth/{provider}/{action}"
        for provider in ("google", "vk", "oauth/{provider}")
        for action in ("start", "callback")
    }
    get_paths = {
        path for path, operations in app.openapi()["paths"].items() if "get" in operations
    }
    assert get_paths & oauth_paths == (oauth_paths if enabled else set())

    response = TestClient(app).get("/api/v1/meta/auth-config")
    assert response.status_code == 200
    assert response.json()["oauth_providers"] == (["google", "vk"] if enabled else [])
    assert response.json()["auth_mode"] == "otp+password"


class TestOAuthGoogle:
    """Тесты для OAuth Google"""

    def test_oauth_google_start(self):
        """Тест начала OAuth потока Google"""
        response = client.get("/api/v1/auth/oauth/google/start")

        assert response.status_code == 200
        data = response.json()
        assert "auth_url" in data
        assert "state" in data
        assert "google.com" in data["auth_url"]
        assert "client_id" in data["auth_url"]
        assert "state=" in data["auth_url"]

    def test_oauth_google_callback_dev(self, monkeypatch):
        """Тест OAuth callback Google в dev режиме"""
        monkeypatch.setenv("DEV_GOOGLE_EMAIL", "testgoogle@example.com")

        response = client.get("/api/v1/auth/oauth/google/callback?code=dev")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["email"] == "testgoogle@example.com"
        assert data["provider"] == "google"
        assert "user_id" in data

    def test_oauth_google_callback_real_code(self):
        """Тест OAuth callback Google с реальным кодом (должен вернуть ошибку)"""
        response = client.get("/api/v1/auth/oauth/google/callback?code=real_code")

        assert response.status_code == 400
        assert (
            response.json()["error"]["message"] == "Real OAuth flow not implemented yet"
        )

    def test_oauth_google_callback_missing_code(self):
        """Тест OAuth callback Google без кода"""
        response = client.get("/api/v1/auth/oauth/google/callback")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "Missing authorization code"

    def test_oauth_google_callback_with_error(self):
        """Тест OAuth callback Google с ошибкой от провайдера"""
        response = client.get("/api/v1/auth/oauth/google/callback?error=access_denied")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "OAuth error: access_denied"


class TestOAuthVK:
    """Тесты для OAuth VK"""

    def test_oauth_vk_start(self):
        """Тест начала OAuth потока VK"""
        response = client.get("/api/v1/auth/oauth/vk/start")

        assert response.status_code == 200
        data = response.json()
        assert "auth_url" in data
        assert "state" in data
        assert "oauth.vk.com" in data["auth_url"]
        assert "client_id" in data["auth_url"]
        assert "state=" in data["auth_url"]
        assert "v=5.199" in data["auth_url"]

    def test_oauth_vk_callback_dev(self, monkeypatch):
        """Тест OAuth callback VK в dev режиме"""
        monkeypatch.setenv("DEV_VK_EMAIL", "testvk@example.com")

        response = client.get("/api/v1/auth/oauth/vk/callback?code=dev")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["email"] == "testvk@example.com"
        assert data["provider"] == "vk"
        assert "user_id" in data

    def test_oauth_vk_callback_real_code(self):
        """Тест OAuth callback VK с реальным кодом (должен вернуть ошибку)"""
        response = client.get("/api/v1/auth/oauth/vk/callback?code=real_code")

        assert response.status_code == 400
        assert (
            response.json()["error"]["message"] == "Real OAuth flow not implemented yet"
        )

    def test_oauth_vk_callback_missing_code(self):
        """Тест OAuth callback VK без кода"""
        response = client.get("/api/v1/auth/oauth/vk/callback")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "Missing authorization code"

    def test_oauth_vk_callback_with_error(self):
        """Тест OAuth callback VK с ошибкой от провайдера"""
        response = client.get("/api/v1/auth/oauth/vk/callback?error=access_denied")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "OAuth error: access_denied"


class TestOAuthUnsupported:
    """Тесты для неподдерживаемых OAuth провайдеров"""

    def test_oauth_unsupported_provider_start(self):
        """Тест начала OAuth потока для неподдерживаемого провайдера"""
        response = client.get("/api/v1/auth/oauth/facebook/start")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "Unsupported provider: facebook"

    def test_oauth_unsupported_provider_callback(self):
        """Тест OAuth callback для неподдерживаемого провайдера"""
        response = client.get("/api/v1/auth/oauth/facebook/callback?code=test")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "Unsupported provider: facebook"


class TestOAuthAccountLinking:
    """Тесты для связывания аккаунтов"""

    def test_oauth_creates_new_user(self, monkeypatch):
        """Тест создания нового пользователя через OAuth"""
        monkeypatch.setenv("DEV_GOOGLE_EMAIL", "newuser@example.com")

        response = client.get("/api/v1/auth/oauth/google/callback?code=dev")

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert data["provider"] == "google"

        # Проверяем, что пользователь создан и подтвержден
        # (в реальной реализации здесь был бы запрос к /auth/me)

    def test_oauth_links_existing_user(self, monkeypatch):
        """Тест связывания с существующим пользователем"""
        monkeypatch.setenv("DEV_GOOGLE_EMAIL", "existing@example.com")

        # Первый OAuth вход (создает пользователя)
        response1 = client.get("/api/v1/auth/oauth/google/callback?code=dev")
        assert response1.status_code == 200
        user_id1 = response1.json()["user_id"]

        # Второй OAuth вход (должен использовать существующего пользователя)
        response2 = client.get("/api/v1/auth/oauth/google/callback?code=dev")
        assert response2.status_code == 200
        user_id2 = response2.json()["user_id"]

        # Должны быть одинаковые ID пользователей
        assert user_id1 == user_id2
