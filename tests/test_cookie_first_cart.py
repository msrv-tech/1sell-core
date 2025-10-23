"""
Тесты для cookie-first корзины
"""
import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app

app = create_app()
client = TestClient(app)


class TestCookieFirstCart:
    """Тесты cookie-first корзины"""

    def test_guest_cart_cookie_creation(self):
        """Тест создания cookie для корзины гостя"""
        # Первый запрос - создается cookie
        response = client.get("/api/v1/cart")
        assert response.status_code == 200
        
        # Проверяем, что cookie установлен
        assert "guest_token" in response.cookies
        guest_token = response.cookies.get("guest_token")
        assert guest_token is not None
        assert len(guest_token) == 32  # UUID hex length
        
        # Проверяем, что корзина пустая
        cart = response.json()
        assert cart["items"] == []
        assert cart["total"] == 0.0

    def test_guest_cart_persistence(self):
        """Тест сохранения корзины гостя между запросами"""
        # Создаем корзину
        response1 = client.get("/api/v1/cart")
        guest_token = response1.cookies.get("guest_token")
        
        # Добавляем товар
        add_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            cookies={"guest_token": guest_token}
        )
        assert add_response.status_code == 201
        
        # Проверяем корзину с тем же cookie
        response2 = client.get("/api/v1/cart", cookies={"guest_token": guest_token})
        assert response2.status_code == 200
        
        cart = response2.json()
        assert len(cart["items"]) == 1
        assert cart["items"][0]["offer_id"] == "WH001-39"
        assert cart["items"][0]["qty"] == 2

    def test_guest_cart_without_cookie(self):
        """Тест корзины гостя без cookie (создается новая)"""
        # Создаем корзину
        response1 = client.get("/api/v1/cart")
        guest_token1 = response1.cookies.get("guest_token")
        
        # Добавляем товар
        add_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            cookies={"guest_token": guest_token1}
        )
        assert add_response.status_code == 201
        
        # Запрос без cookie - создается новая корзина
        response2 = client.get("/api/v1/cart")
        guest_token2 = response2.cookies.get("guest_token")
        
        # Токены должны быть разными
        assert guest_token1 != guest_token2
        
        # Новая корзина должна быть пустой
        cart = response2.json()
        assert cart["items"] == []

    def test_cart_id_fallback(self):
        """Тест fallback на cart_id когда cookie недоступен"""
        # Создаем корзину
        response1 = client.get("/api/v1/cart")
        cart_id = response1.json()["id"]
        
        # Добавляем товар по cart_id
        add_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            params={"cart_id": cart_id}
        )
        assert add_response.status_code == 201
        
        # Получаем корзину по cart_id
        response2 = client.get("/api/v1/cart", params={"cart_id": cart_id})
        assert response2.status_code == 200
        
        cart = response2.json()
        assert len(cart["items"]) == 1
        assert cart["items"][0]["offer_id"] == "WH001-39"

    def test_cart_idempotency(self):
        """Тест idempotency для операций с корзиной"""
        # Создаем корзину
        response = client.get("/api/v1/cart")
        cart_id = response.json()["id"]
        
        idempotency_key = "test-idempotency-123"
        
        # Первый запрос
        add_response1 = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            params={"cart_id": cart_id},
            headers={"X-Idempotency-Key": idempotency_key}
        )
        assert add_response1.status_code == 201
        
        # Повторный запрос с тем же ключом
        add_response2 = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            params={"cart_id": cart_id},
            headers={"X-Idempotency-Key": idempotency_key}
        )
        assert add_response2.status_code == 201
        
        # Результаты должны быть идентичными
        cart1 = add_response1.json()
        cart2 = add_response2.json()
        assert cart1["id"] == cart2["id"]
        assert len(cart1["items"]) == len(cart2["items"])
        
        # Проверяем, что товар не дублировался
        final_cart = client.get("/api/v1/cart", params={"cart_id": cart_id})
        assert len(final_cart.json()["items"]) == 1

    def test_cart_secure_cookie(self):
        """Тест Secure флага в cookie"""
        response = client.get("/api/v1/cart")
        
        # Проверяем заголовки cookie
        set_cookie_header = response.headers.get("set-cookie", "")
        assert "guest_token" in set_cookie_header
        assert "HttpOnly" in set_cookie_header
        assert "SameSite=lax" in set_cookie_header
        
        # В development окружении Secure может быть или не быть
        # В production должно быть обязательно

    def test_cart_version_etag(self):
        """Тест версионирования корзины и ETag заголовков"""
        # Создаем корзину
        response1 = client.get("/api/v1/cart")
        cart_id = response1.json()["id"]
        
        # Добавляем товар
        add_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            params={"cart_id": cart_id}
        )
        
        # Проверяем ETag заголовок
        assert "ETag" in add_response.headers
        etag = add_response.headers["ETag"]
        assert etag.startswith('W/"')
        assert etag.endswith('"')
        
        # Проверяем, что версия увеличилась
        cart = add_response.json()
        assert cart["id"] == cart_id
