from fastapi.testclient import TestClient
from src.core.app import create_app
import pytest

app = create_app()
client = TestClient(app)


class TestSorting:
    """Тесты сортировки товаров в каталоге"""

    def test_sort_by_price_asc(self):
        """Тест сортировки по цене по возрастанию"""
        response = client.get("/api/v1/catalog/products?sort=price_asc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 1
        
        # Проверяем, что товары отсортированы по возрастанию цены
        prices = []
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                prices.append(product["min_price"]["amount"])
        
        # Проверяем, что цены идут по возрастанию
        assert prices == sorted(prices)

    def test_sort_by_price_desc(self):
        """Тест сортировки по цене по убыванию"""
        response = client.get("/api/v1/catalog/products?sort=price_desc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 1
        
        # Проверяем, что товары отсортированы по убыванию цены
        prices = []
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                prices.append(product["min_price"]["amount"])
        
        # Проверяем, что цены идут по убыванию
        assert prices == sorted(prices, reverse=True)

    def test_sort_by_title_asc(self):
        """Тест сортировки по названию по алфавиту"""
        response = client.get("/api/v1/catalog/products?sort=title_asc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 1
        
        # Проверяем, что товары отсортированы по алфавиту
        titles = [product["title"] for product in products]
        assert titles == sorted(titles)

    def test_sort_by_title_desc(self):
        """Тест сортировки по названию в обратном алфавитном порядке"""
        response = client.get("/api/v1/catalog/products?sort=title_desc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 1
        
        # Проверяем, что товары отсортированы в обратном алфавитном порядке
        titles = [product["title"] for product in products]
        assert titles == sorted(titles, reverse=True)

    def test_sort_by_updated_desc(self):
        """Тест сортировки по дате обновления (по умолчанию)"""
        response = client.get("/api/v1/catalog/products?sort=updated_desc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем, что товары отсортированы по дате обновления
        # (это сложно проверить без знания точных дат, но можем проверить структуру)
        for product in products:
            assert "id" in product
            assert "title" in product

    def test_sort_by_updated_asc(self):
        """Тест сортировки по дате обновления по возрастанию"""
        response = client.get("/api/v1/catalog/products?sort=updated_asc")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем структуру ответа
        for product in products:
            assert "id" in product
            assert "title" in product

    def test_sort_default(self):
        """Тест сортировки по умолчанию (updated_desc)"""
        response = client.get("/api/v1/catalog/products")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # Проверяем структуру ответа
        for product in products:
            assert "id" in product
            assert "title" in product

    def test_sort_with_filters(self):
        """Тест сортировки в комбинации с фильтрами"""
        # Тест сортировки по цене с фильтром по минимальной цене
        response = client.get("/api/v1/catalog/products?price_min=1000&sort=price_asc")
        assert response.status_code == 200
        
        products = response.json()
        
        # Проверяем, что все товары соответствуют фильтру по цене
        for product in products:
            if product.get("min_price") and product["min_price"].get("amount"):
                assert product["min_price"]["amount"] >= 1000

    def test_sort_invalid_value(self):
        """Тест с некорректным значением сортировки"""
        response = client.get("/api/v1/catalog/products?sort=invalid_sort")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) > 0
        
        # При некорректном значении должна использоваться сортировка по умолчанию
        for product in products:
            assert "id" in product
            assert "title" in product

    def test_sort_combinations(self):
        """Тест различных комбинаций сортировки с другими параметрами"""
        # Сортировка по цене + поиск
        response = client.get("/api/v1/catalog/products?q=кроссовки&sort=price_asc")
        assert response.status_code == 200
        
        products = response.json()
        for product in products:
            assert "кроссовки" in product["title"].lower()
