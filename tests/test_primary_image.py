"""Тесты для primary_image_url в ProductPublic"""
from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app
from test_utils import setup_test_images, clear_test_images, set_empty_test_images, get_test_products

client = TestClient(create_app())


@pytest.fixture(scope="module", autouse=True)
def ensure_test_data():
    """Ensure test data exists before running primary image tests"""
    from src.core.db import session_scope
    from sqlalchemy import text
    
    with session_scope() as s:
        count = s.execute(text("SELECT COUNT(*) FROM products WHERE id = 'mens-hoodie'")).fetchone()[0]
        if count == 0:
            # Re-seed if data was cleaned up by other tests
            import sys
            import os
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
            from scripts.seed_clothing_store import main as seed_main
            print("\n🔄 Re-seeding database for primary image tests...")
            seed_main()
            print("✅ Database re-seeded\n")
    yield


def test_catalog_products_with_primary_image():
    """Тест получения каталога с primary_image_url"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Используем реальный продукт из сида одежды
    get_test_products()
    product_id = "mens-hoodie"
    
    product = next((p for p in products if p["id"] == product_id), None)
    assert product is not None
    assert "primary_image_url" in product
    assert product["primary_image_url"] == 'http://localhost:8000/media/hoodie1.jpg'
    # Поле images больше не возвращается в API каталога


def test_catalog_products_without_images():
    """Тест получения каталога без изображений"""
    # Очищаем изображения у тестовых продуктов
    clear_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    get_test_products()
    product_id = "mens-hoodie"
    
    product = next((p for p in products if p["id"] == product_id), None)
    assert product is not None
    assert "primary_image_url" in product
    assert product["primary_image_url"] is None
    # Поле images больше не возвращается в API каталога


def test_catalog_products_with_empty_images():
    """Тест получения каталога с пустым списком изображений"""
    # Устанавливаем пустой список изображений
    set_empty_test_images(client)

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    get_test_products()
    product_id = "mens-hoodie"
    
    product = next((p for p in products if p["id"] == product_id), None)
    assert product is not None
    assert "primary_image_url" in product
    assert product["primary_image_url"] is None
    # Поле images больше не возвращается в API каталога


def test_catalog_products_with_single_image():
    """Тест получения каталога с одним изображением"""
    # Настраиваем одно изображение для тестового продукта
    from src.core.db import session_scope
    from sqlalchemy import MetaData, Table, update
    
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        s.execute(
            update(t_products)
            .where(t_products.c.id == "mens-hoodie")
            .values(images=json.dumps(['http://localhost:8000/media/single_image.jpg']))
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product = next((p for p in products if p["id"] == "mens-hoodie"), None)
    assert product is not None
    assert "primary_image_url" in product
    assert product["primary_image_url"] == 'http://localhost:8000/media/single_image.jpg'
    # Поле images больше не возвращается в API каталога


def test_catalog_products_with_invalid_json():
    """Тест обработки некорректного JSON в images"""
    # Устанавливаем некорректный JSON
    from src.core.db import session_scope
    from sqlalchemy import MetaData, Table, update
    
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        s.execute(
            update(t_products)
            .where(t_products.c.id == "mens-hoodie")
            .values(images="invalid json")
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product = next((p for p in products if p["id"] == "mens-hoodie"), None)
    assert product is not None
    assert "primary_image_url" in product
    assert product["primary_image_url"] is None


def test_catalog_products_search_with_primary_image():
    """Тест поиска продуктов с primary_image_url"""
    # Настраиваем изображения для тестовых продуктов
    setup_test_images(client)

    response = client.get("/api/v1/catalog/products?q=толстовка")
    assert response.status_code == 200
    products = response.json()

    # Проверяем, что найденный продукт имеет primary_image_url
    assert len(products) > 0
    for product in products:
        assert "primary_image_url" in product
        if product["id"] == "mens-hoodie":
            assert product["primary_image_url"] == 'http://localhost:8000/media/hoodie1.jpg'


def test_product_public_model_validation():
    """Тест валидации модели ProductPublic с primary_image_url"""
    from src.core.models.catalog import ProductPublic
    
    # Тест с primary_image_url
    product_with_image = ProductPublic(
        id="test-1",
        title="Test Product",
        primary_image_url="http://example.com/img1.jpg"
    )
    assert product_with_image.primary_image_url == "http://example.com/img1.jpg"
    
    # Тест без primary_image_url
    product_without_image = ProductPublic(
        id="test-2",
        title="Test Product 2"
    )
    assert product_without_image.primary_image_url is None
    
    # Тест с None в primary_image_url
    product_none_image = ProductPublic(
        id="test-3",
        title="Test Product 3",
        primary_image_url=None
    )
    assert product_none_image.primary_image_url is None