import os

from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


class TestMetaAuthConfig:
    """Тесты для эндпоинта GET /meta/auth-config"""

    def test_auth_config_default(self):
        """Тест получения конфигурации аутентификации по умолчанию"""
        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()

        # Проверяем структуру ответа
        assert "auth_mode" in data
        assert "oauth_providers" in data
        assert "access_ttl_seconds" in data
        assert "refresh_ttl_seconds" in data

        expected_auth_mode = os.getenv("AUTH_MODE", "otp")
        expected_providers = [p.strip() for p in os.getenv("OAUTH_PROVIDERS", "google,vk").split(",") if p.strip()]
        expected_access_ttl = int(os.getenv("ACCESS_TTL_SECONDS", "900") or 900)
        expected_refresh_ttl = int(os.getenv("REFRESH_TTL_SECONDS", str(30 * 24 * 60 * 60)) or 30 * 24 * 60 * 60)

        assert data["auth_mode"] == expected_auth_mode
        assert data["oauth_providers"] == expected_providers
        assert data["access_ttl_seconds"] == expected_access_ttl
        assert data["refresh_ttl_seconds"] == expected_refresh_ttl

    def test_auth_config_custom(self, monkeypatch):
        """Тест получения конфигурации с кастомными настройками"""
        monkeypatch.setenv("AUTH_MODE", "password")
        monkeypatch.setenv("OAUTH_PROVIDERS", "google")
        monkeypatch.setenv("ACCESS_TTL_SECONDS", "1800")
        monkeypatch.setenv("REFRESH_TTL_SECONDS", "604800")

        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()

        assert data["auth_mode"] == "password"
        assert data["oauth_providers"] == ["google"]
        assert data["access_ttl_seconds"] == 1800
        assert data["refresh_ttl_seconds"] == 604800

    def test_auth_config_cache_headers(self):
        """Тест кэш-заголовков"""
        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200

        # Проверяем кэш-заголовки
        assert "Cache-Control" in response.headers
        assert response.headers["Cache-Control"] == "public, max-age=60"

        assert "ETag" in response.headers
        etag = response.headers["ETag"]
        assert etag.startswith('"')
        assert etag.endswith('"')

    def test_auth_config_etag_changes(self, monkeypatch):
        """Тест изменения ETag при изменении конфигурации"""
        # Первый запрос
        response1 = client.get("/api/v1/meta/auth-config")
        etag1 = response1.headers["ETag"]
        original_mode = response1.json()["auth_mode"]

        # Изменяем конфигурацию
        monkeypatch.setenv("AUTH_MODE", "password")

        # Второй запрос
        response2 = client.get("/api/v1/meta/auth-config")
        etag2 = response2.headers["ETag"]

        # ETag должен измениться
        assert etag1 != etag2

        # Данные должны измениться
        assert response1.json()["auth_mode"] == original_mode
        assert response2.json()["auth_mode"] == "password"

    def test_auth_config_oauth_providers_parsing(self, monkeypatch):
        """Тест парсинга списка OAuth провайдеров"""
        monkeypatch.setenv("OAUTH_PROVIDERS", "google,vk,facebook")

        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()
        assert data["oauth_providers"] == ["google", "vk", "facebook"]

    def test_auth_config_oauth_providers_with_spaces(self, monkeypatch):
        """Тест парсинга OAuth провайдеров с пробелами"""
        monkeypatch.setenv("OAUTH_PROVIDERS", "google, vk , facebook")

        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()
        assert data["oauth_providers"] == ["google", "vk", "facebook"]

    def test_auth_config_empty_oauth_providers(self, monkeypatch):
        """Тест пустого списка OAuth провайдеров"""
        monkeypatch.setenv("OAUTH_PROVIDERS", "")

        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()
        assert data["oauth_providers"] == []

    def test_auth_config_invalid_ttl_values(self, monkeypatch):
        """Тест обработки неверных значений TTL"""
        monkeypatch.setenv("ACCESS_TTL_SECONDS", "invalid")
        monkeypatch.setenv("REFRESH_TTL_SECONDS", "not_a_number")

        # Должны использоваться значения по умолчанию
        response = client.get("/api/v1/meta/auth-config")

        assert response.status_code == 200
        data = response.json()
        assert data["access_ttl_seconds"] == 900
        assert data["refresh_ttl_seconds"] == 2592000
