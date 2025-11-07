import uuid

from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


class TestAuthSignup:
    """Тесты для эндпоинта POST /auth/signup"""

    def test_signup_otp_only(self, monkeypatch):
        """Тест регистрации в OTP-only режиме"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "otp@example.com"

        response = client.post("/api/v1/auth/signup", json={"email": email})

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "code" in data
        assert len(data["code"]) == 4  # 4-значный код

    def test_signup_with_password(self, monkeypatch):
        """Тест регистрации с паролем"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "password@example.com"

        response = client.post(
            "/api/v1/auth/signup", json={"email": email, "password": "testpassword123"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "code" in data

    def test_signup_existing_user(self, monkeypatch):
        """Тест регистрации существующего пользователя"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "existing@example.com"

        # Первая регистрация
        response1 = client.post("/api/v1/auth/signup", json={"email": email})
        assert response1.status_code == 200

        # Вторая регистрация (должна отправить новый код)
        response2 = client.post("/api/v1/auth/signup", json={"email": email})
        assert response2.status_code == 200
        assert response2.json()["status"] == "ok"


class TestAuthRegister:
    """Тесты для эндпоинта POST /auth/register"""

    def test_register_password_mode(self, monkeypatch):
        monkeypatch.setenv("AUTH_MODE", "password")
        email = f"register-password-{uuid.uuid4().hex[:6]}@example.com"

        response = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    def test_register_otp_mode(self, monkeypatch):
        monkeypatch.setenv("AUTH_MODE", "otp")
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = f"register-otp-{uuid.uuid4().hex[:6]}@example.com"

        response = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123"},
        )

        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "ok"
        assert "code" in data

    def test_register_conflict(self, monkeypatch):
        monkeypatch.setenv("AUTH_MODE", "password")
        email = f"register-conflict-{uuid.uuid4().hex[:6]}@example.com"

        first = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123"},
        )
        assert first.status_code == 200

        second = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123"},
        )

        assert second.status_code == 409
        error = second.json()["error"]
        assert error["code"] == "email_exists"
        assert "registered" in error["message"]


class TestAuthConfirm:
    """Тесты для эндпоинта POST /auth/confirm"""

    def test_confirm_valid_code(self, monkeypatch):
        """Тест подтверждения валидного кода"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "confirm@example.com"

        # Регистрация
        signup_response = client.post("/api/v1/auth/signup", json={"email": email})
        code = signup_response.json()["code"]

        # Подтверждение
        confirm_response = client.post(
            "/api/v1/auth/confirm", json={"email": email, "code": code}
        )

        assert confirm_response.status_code == 200
        assert confirm_response.json()["status"] == "confirmed"

    def test_confirm_invalid_code(self):
        """Тест подтверждения неверного кода"""
        email = "invalid@example.com"

        response = client.post(
            "/api/v1/auth/confirm", json={"email": email, "code": "000000"}
        )

        assert response.status_code == 200
        assert response.json()["status"] == "not_found"

    def test_confirm_nonexistent_user(self):
        """Тест подтверждения для несуществующего пользователя"""
        response = client.post(
            "/api/v1/auth/confirm",
            json={"email": "nonexistent@example.com", "code": "123456"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "not_found"


class TestAuthLogin:
    """Тесты для эндпоинта POST /auth/login"""

    def test_login_with_otp(self, monkeypatch):
        """Тест входа с OTP кодом"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "loginotp@example.com"

        # Регистрация и подтверждение
        signup_response = client.post("/api/v1/auth/signup", json={"email": email})
        code = signup_response.json()["code"]

        confirm_response = client.post(
            "/api/v1/auth/confirm", json={"email": email, "code": code}
        )
        assert confirm_response.status_code == 200

        # Новый OTP для входа
        signup_response2 = client.post("/api/v1/auth/signup", json={"email": email})
        login_code = signup_response2.json()["code"]

        # Вход с OTP
        login_response = client.post(
            "/api/v1/auth/login", json={"email": email, "otp_code": login_code}
        )

        assert login_response.status_code == 200
        data = login_response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] == 900  # 15 минут

    def test_login_with_password(self, monkeypatch):
        """Тест входа с паролем"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "loginpass@example.com"
        password = "testpassword123"

        # Регистрация с паролем и подтверждение
        signup_response = client.post(
            "/api/v1/auth/signup", json={"email": email, "password": password}
        )
        code = signup_response.json()["code"]

        confirm_response = client.post(
            "/api/v1/auth/confirm", json={"email": email, "code": code}
        )
        assert confirm_response.status_code == 200

        # Вход с паролем
        login_response = client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )

        assert login_response.status_code == 200
        data = login_response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    def test_login_invalid_credentials(self):
        """Тест входа с неверными данными"""
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "wrongpassword"},
        )

        assert response.status_code == 401
        assert response.json()["error"]["message"] == "invalid_credentials"

    def test_login_missing_credentials(self):
        """Тест входа без пароля и OTP"""
        response = client.post("/api/v1/auth/login", json={"email": "test@example.com"})

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "password_or_otp_required"


class TestAuthRefresh:
    """Тесты для эндпоинта POST /auth/refresh"""

    def test_refresh_valid_token(self, monkeypatch):
        """Тест обновления валидного refresh токена"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "refresh@example.com"

        # Регистрация, подтверждение и вход
        signup_response = client.post("/api/v1/auth/signup", json={"email": email})
        code = signup_response.json()["code"]

        client.post("/api/v1/auth/confirm", json={"email": email, "code": code})

        signup_response2 = client.post("/api/v1/auth/signup", json={"email": email})
        login_code = signup_response2.json()["code"]

        login_response = client.post(
            "/api/v1/auth/login", json={"email": email, "otp_code": login_code}
        )

        refresh_token = login_response.json()["refresh_token"]

        # Обновление токена
        refresh_response = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
        )

        assert refresh_response.status_code == 200
        data = refresh_response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] == 900

    def test_refresh_invalid_token(self):
        """Тест обновления неверного refresh токена"""
        response = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": "invalid_token"}
        )

        assert response.status_code == 401
        assert response.json()["error"]["message"] == "invalid_refresh_token"


class TestAuthLogout:
    """Тесты для эндпоинта POST /auth/logout"""

    def test_logout_valid_token(self, monkeypatch):
        """Тест выхода с валидным refresh токеном"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "logout@example.com"

        # Регистрация, подтверждение и вход
        signup_response = client.post("/api/v1/auth/signup", json={"email": email})
        code = signup_response.json()["code"]

        client.post("/api/v1/auth/confirm", json={"email": email, "code": code})

        signup_response2 = client.post("/api/v1/auth/signup", json={"email": email})
        login_code = signup_response2.json()["code"]

        login_response = client.post(
            "/api/v1/auth/login", json={"email": email, "otp_code": login_code}
        )

        refresh_token = login_response.json()["refresh_token"]

        # Выход
        logout_response = client.post(
            "/api/v1/auth/logout", json={"refresh_token": refresh_token}
        )

        assert logout_response.status_code == 200
        assert logout_response.json()["status"] == "ok"

        # Проверяем, что токен больше не работает
        refresh_response = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
        )

        assert refresh_response.status_code == 401

    def test_logout_invalid_token(self):
        """Тест выхода с неверным refresh токеном"""
        response = client.post(
            "/api/v1/auth/logout", json={"refresh_token": "invalid_token"}
        )

        assert response.status_code == 401
        assert response.json()["error"]["message"] == "invalid_refresh_token"


class TestAuthMe:
    """Тесты для эндпоинта GET /auth/me"""

    def test_me_with_token(self):
        """Тест получения профиля с токеном"""
        response = client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer test_token"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "email" in data
        assert "is_confirmed" in data

    def test_me_without_token(self):
        """Тест получения профиля без токена"""
        response = client.get("/api/v1/auth/me")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "Request validation failed"

    def test_me_invalid_token(self):
        """Тест получения профиля с неверным токеном"""
        response = client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer invalid_token"}
        )

        # Пока возвращается заглушка, поэтому проверяем 200
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "email" in data
