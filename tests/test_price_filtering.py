from fastapi.testclient import TestClient
from src.core.app import create_app
import pytest

app = create_app()
client = TestClient(app)


class TestPriceFiltering:
    """Тесты фильтрации по цене в каталоге"""

    def test_price_min_filter(self):
        """Тест фильтрации по минимальной цене"""
        # Тест с минимальной ценой 4000
        response = client.get("/api/v1/catalog/products?price_min=4000")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем, что все продукты имеют цену >= 4000
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                assert product["min_price"]["amount"] >= 4000

    def test_price_max_filter(self):
        """Тест фильтрации по максимальной цене"""
        # Тест с максимальной ценой 3000
        response = client.get("/api/v1/catalog/products?price_max=3000")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем, что все продукты имеют цену <= 3000
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                assert product["min_price"]["amount"] <= 3000

    def test_price_range_filter(self):
        """Тест фильтрации по диапазону цен"""
        # Тест с диапазоном цен от 1000 до 5000
        response = client.get("/api/v1/catalog/products?price_min=1000&price_max=5000")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем, что все продукты имеют цену в диапазоне 1000-5000
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                price = product["min_price"]["amount"]
                assert 1000 <= price <= 5000

    def test_price_filter_no_results(self):
        """Тест фильтрации по цене без результатов"""
        # Тест с очень высокой минимальной ценой
        response = client.get("/api/v1/catalog/products?price_min=100000")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) == 0

    def test_price_filter_with_other_filters(self):
        """Тест комбинации фильтра по цене с другими фильтрами"""
        # Тест с фильтром по цене и поиском
        response = client.get("/api/v1/catalog/products?price_min=1000&q=кроссовки")
        assert response.status_code == 200
        
        products = response.json()
        
        # Проверяем, что все продукты соответствуют обоим фильтрам
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                assert product["min_price"]["amount"] >= 1000
            assert "кроссовки" in product["title"].lower()

    def test_price_filter_invalid_values(self):
        """Тест с некорректными значениями цен"""
        # Тест с отрицательной ценой
        response = client.get("/api/v1/catalog/products?price_min=-100")
        assert response.status_code == 200
        
        # Тест с некорректным форматом
        response = client.get("/api/v1/catalog/products?price_min=abc")
        assert response.status_code == 400  # Bad Request error
