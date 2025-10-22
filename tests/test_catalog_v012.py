"""Тесты для Catalog API версии 0.1.12"""
from __future__ import annotations

from fastapi.testclient import TestClient
from src.core.app import create_app
from test_utils import setup_test_images, clear_test_images

client = TestClient(create_app())


def test_catalog_products_v012_structure():
    """Тест структуры ProductPublic согласно контракту 0.1.12"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Проверяем структуру первого продукта
    if products:
        product = products[0]
        required_fields = ["id", "title"]
        optional_fields = ["external_id", "category", "updated_at", "min_price", "primary_image_url", "attributes"]
        
        # Проверяем обязательные поля
        for field in required_fields:
            assert field in product, f"Missing required field: {field}"
        
        # Проверяем, что опциональные поля либо есть, либо отсутствуют корректно
        for field in optional_fields:
            if field in product:
                # Если поле есть, проверяем его тип
                if field == "min_price":
                    assert isinstance(product[field], dict) or product[field] is None
                elif field == "updated_at":
                    assert isinstance(product[field], str) or product[field] is None
                elif field == "attributes":
                    assert isinstance(product[field], dict) or product[field] is None
                else:
                    assert isinstance(product[field], str) or product[field] is None


def test_catalog_products_with_brand_category():
    """Тест продуктов с брендом и категорией"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Находим продукт с брендом и категорией
    product_with_brand = next((p for p in products if p.get("attributes", {}).get("brand")), None)
    assert product_with_brand is not None
    assert "attributes" in product_with_brand
    assert "brand" in product_with_brand["attributes"]
    assert product_with_brand["attributes"]["brand"] is not None
    
    # Находим продукт с категорией
    product_with_category = next((p for p in products if p.get("category")), None)
    assert product_with_category is not None
    assert "category" in product_with_category
    assert product_with_category["category"] is not None


def test_catalog_products_with_min_price():
    """Тест продуктов с минимальной ценой"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Проверяем, что у продуктов есть min_price
    products_with_price = [p for p in products if p.get("min_price")]
    assert len(products_with_price) > 0
    
    for product in products_with_price:
        min_price = product["min_price"]
        assert "amount" in min_price
        assert "currency" in min_price
        assert isinstance(min_price["amount"], (int, float))
        assert isinstance(min_price["currency"], str)


def test_catalog_products_with_primary_image():
    """Тест продуктов с основным изображением"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Проверяем, что у продуктов есть primary_image_url
    products_with_image = [p for p in products if p.get("primary_image_url")]
    assert len(products_with_image) > 0
    
    for product in products_with_image:
        assert isinstance(product["primary_image_url"], str)
        assert product["primary_image_url"].startswith("http")


def test_catalog_products_without_images():
    """Тест продуктов без изображений"""
    # Очищаем изображения у тестовых продуктов
    clear_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Проверяем, что у продуктов из нашего сида одежды нет primary_image_url
    # (игнорируем продукты p-100, p-200 которые остались от предыдущих тестов)
    clothing_products = [p for p in products if not p["id"].startswith("p-")]
    
    for product in clothing_products:
        assert product.get("primary_image_url") is None


def test_catalog_products_search():
    """Тест поиска продуктов"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    # Поиск по названию
    response = client.get("/api/v1/catalog/products?q=толстовка")
    assert response.status_code == 200
    products = response.json()
    
    # Проверяем, что найдены продукты
    assert len(products) > 0
    
    # Проверяем, что все найденные продукты содержат поисковый запрос
    for product in products:
        assert "толстовка" in product["title"].lower()


def test_catalog_products_pagination():
    """Тест пагинации продуктов"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()
    
    # Проверяем, что есть продукты
    assert len(products) > 0
    
    # Проверяем, что продукты отсортированы по дате обновления
    # (самые новые первыми)
    for i in range(len(products) - 1):
        current = products[i]
        next_product = products[i + 1]
        
        # Если у обоих есть updated_at, проверяем сортировку
        if current.get("updated_at") and next_product.get("updated_at"):
            assert current["updated_at"] >= next_product["updated_at"]


def test_catalog_products_cache_headers():
    """Тест заголовков кеширования"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    
    # Проверяем заголовки кеширования
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers
    
    cache_control = response.headers["Cache-Control"]
    assert "public" in cache_control
    assert "max-age" in cache_control


def test_catalog_products_etag():
    """Тест ETag для кеширования"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    # Первый запрос
    response1 = client.get("/api/v1/catalog/products")
    assert response1.status_code == 200
    etag1 = response1.headers.get("ETag")
    assert etag1 is not None
    
    # Второй запрос
    response2 = client.get("/api/v1/catalog/products")
    assert response2.status_code == 200
    etag2 = response2.headers.get("ETag")
    assert etag2 is not None
    
    # ETag должен быть одинаковым
    assert etag1 == etag2


def test_catalog_products_empty_result():
    """Тест пустого результата поиска"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    # Поиск по несуществующему товару
    response = client.get("/api/v1/catalog/products?q=несуществующий_товар")
    assert response.status_code == 200
    products = response.json()
    
    # Результат должен быть пустым
    assert len(products) == 0