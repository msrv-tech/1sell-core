"""
Тесты для мёрджа корзины при логине
"""
import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app

app = create_app()
client = TestClient(app)


class TestCartMerge:
    """Тесты мёрджа корзины при логине"""

    def test_cart_merge_on_login(self):
        """Тест мёрджа корзины гостя в корзину пользователя при логине"""
        # 1. Создаем корзину гостя и добавляем товар
        guest_response = client.get("/api/v1/cart")
        assert guest_response.status_code == 200
        
        guest_cart = guest_response.json()
        guest_token = guest_response.cookies.get("guest_token")
        
        # Добавляем товар в корзину гостя (используем cookie)
        add_item_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-39", "qty": 2},
            cookies={"guest_token": guest_token}
        )
        assert add_item_response.status_code == 201
        
        guest_cart_after_add = add_item_response.json()
        assert len(guest_cart_after_add["items"]) == 1
        assert guest_cart_after_add["items"][0]["offer_id"] == "WH001-39"
        assert guest_cart_after_add["items"][0]["qty"] == 2
        
        # 2. Регистрируем пользователя
        signup_response = client.post(
            "/api/v1/auth/signup",
            json={"email": "test@example.com", "password": "password123"}
        )
        assert signup_response.status_code == 200
        
        # 3. Подтверждаем регистрацию (в dev режиме)
        confirm_response = client.post(
            "/api/v1/auth/confirm",
            json={"email": "test@example.com", "code": "123456"}
        )
        assert confirm_response.status_code == 200
        
        # 4. Логинимся (должен произойти мёрдж корзины)
        # Устанавливаем cookie гостя на клиенте
        client.cookies.set("guest_token", guest_response.cookies.get("guest_token"))
        
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "test@example.com", "password": "password123"}
        )
        assert login_response.status_code == 200
        
        login_data = login_response.json()
        assert "access_token" in login_data
        assert "refresh_token" in login_data
        
        # 5. Проверяем, что корзина пользователя содержит товары из корзины гостя
        user_cart_response = client.get(
            "/api/v1/cart",
            headers={"Authorization": f"Bearer {login_data['access_token']}"}
        )
        assert user_cart_response.status_code == 200
        
        user_cart = user_cart_response.json()
        assert len(user_cart["items"]) == 1
        assert user_cart["items"][0]["offer_id"] == "WH001-39"
        assert user_cart["items"][0]["qty"] == 2
        
        # 6. Проверяем, что корзина гостя больше не существует
        # Поскольку корзина гостя была удалена, запрос без авторизации создаст новую
        guest_cart_check = client.get("/api/v1/cart")
        assert guest_cart_check.status_code == 200
        
        # Новая корзина гостя должна быть пустой
        new_guest_cart = guest_cart_check.json()
        assert len(new_guest_cart["items"]) == 0

    def test_cart_merge_with_existing_user_cart(self):
        """Тест мёрджа корзины гостя в существующую корзину пользователя"""
        # 1. Регистрируем и логинимся пользователем
        signup_response = client.post(
            "/api/v1/auth/signup",
            json={"email": "user2@example.com", "password": "password123"}
        )
        assert signup_response.status_code == 200
        
        confirm_response = client.post(
            "/api/v1/auth/confirm",
            json={"email": "user2@example.com", "code": "123456"}
        )
        assert confirm_response.status_code == 200
        
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "user2@example.com", "password": "password123"}
        )
        assert login_response.status_code == 200
        
        login_data = login_response.json()
        
        # 2. Добавляем товар в корзину пользователя
        user_cart_response = client.get(
            "/api/v1/cart",
            headers={"Authorization": f"Bearer {login_data['access_token']}"}
        )
        assert user_cart_response.status_code == 200
        
        user_cart = user_cart_response.json()
        user_cart_id = user_cart["id"]
        
        add_item_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-35", "qty": 1},
            headers={"Authorization": f"Bearer {login_data['access_token']}"},
            params={"cart_id": user_cart_id}
        )
        assert add_item_response.status_code == 201
        
        # 3. Создаем корзину гостя с тем же товаром
        guest_response = client.get("/api/v1/cart")
        assert guest_response.status_code == 200
        
        guest_cart = guest_response.json()
        guest_cart_id = guest_cart["id"]
        
        # Добавляем тот же товар в корзину гостя
        add_guest_item_response = client.post(
            "/api/v1/cart/items",
            json={"offer_id": "WH001-35", "qty": 3},
            params={"cart_id": guest_cart_id}
        )
        assert add_guest_item_response.status_code == 201
        
        # 4. Логинимся снова (мёрдж корзины)
        login_response2 = client.post(
            "/api/v1/auth/login",
            json={"email": "user2@example.com", "password": "password123"},
            cookies=guest_response.cookies
        )
        assert login_response2.status_code == 200
        
        # 5. Проверяем, что количества сложились
        final_cart_response = client.get(
            "/api/v1/cart",
            headers={"Authorization": f"Bearer {login_data['access_token']}"}
        )
        assert final_cart_response.status_code == 200
        
        final_cart = final_cart_response.json()
        assert len(final_cart["items"]) == 1
        assert final_cart["items"][0]["offer_id"] == "WH001-35"
        assert final_cart["items"][0]["qty"] == 4  # 1 + 3
