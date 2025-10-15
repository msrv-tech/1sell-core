"""Тесты для primary_image_url в ProductPublic"""
from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, text

client = TestClient(create_app())


def test_catalog_products_with_primary_image():
    """Тест получения каталога с primary_image_url"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Добавляем изображения к продукту p-100
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images=json.dumps([
                'http://localhost:8000/media/p100_img1.jpg',
                'http://localhost:8000/media/p100_img2.jpg',
                'http://localhost:8000/media/p100_img3.jpg'
            ]))
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert "primary_image_url" in product_100
    assert product_100["primary_image_url"] == 'http://localhost:8000/media/p100_img1.jpg'
    assert "images" in product_100
    assert len(product_100["images"]) == 3


def test_catalog_products_without_images():
    """Тест получения каталога без изображений"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Убеждаемся, что у продукта нет изображений
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images=None)
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert "primary_image_url" in product_100
    assert product_100["primary_image_url"] is None
    assert "images" in product_100
    assert product_100["images"] == []


def test_catalog_products_with_empty_images():
    """Тест получения каталога с пустым списком изображений"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Устанавливаем пустой список изображений
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images=json.dumps([]))
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert "primary_image_url" in product_100
    assert product_100["primary_image_url"] is None
    assert "images" in product_100
    assert product_100["images"] == []


def test_catalog_products_with_single_image():
    """Тест получения каталога с одним изображением"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Добавляем одно изображение к продукту
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images=json.dumps(['http://localhost:8000/media/single_image.jpg']))
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert "primary_image_url" in product_100
    assert product_100["primary_image_url"] == 'http://localhost:8000/media/single_image.jpg'
    assert "images" in product_100
    assert len(product_100["images"]) == 1
    assert product_100["images"][0] == 'http://localhost:8000/media/single_image.jpg'


def test_catalog_products_with_invalid_json():
    """Тест обработки некорректного JSON в images"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Устанавливаем некорректный JSON
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images="invalid json")
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert "primary_image_url" in product_100
    assert product_100["primary_image_url"] is None
    assert "images" in product_100
    assert product_100["images"] == []


def test_catalog_products_search_with_primary_image():
    """Тест поиска продуктов с primary_image_url"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Добавляем изображения к продукту p-100
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(images=json.dumps(['http://localhost:8000/media/search_test.jpg']))
        )
        s.commit()

    # Ищем продукт по названию
    response = client.get("/api/v1/catalog/products?q=Product")
    assert response.status_code == 200
    products = response.json()

    # Проверяем, что найденные продукты имеют primary_image_url
    for product in products:
        assert "primary_image_url" in product
        if product["id"] == "p-100":
            assert product["primary_image_url"] == 'http://localhost:8000/media/search_test.jpg'


def test_product_public_model_validation():
    """Тест валидации модели ProductPublic с primary_image_url"""
    from src.core.models.catalog import ProductPublic
    
    # Тест с primary_image_url
    product_with_image = ProductPublic(
        id="test-1",
        title="Test Product",
        images=["http://example.com/img1.jpg", "http://example.com/img2.jpg"],
        primary_image_url="http://example.com/img1.jpg"
    )
    assert product_with_image.primary_image_url == "http://example.com/img1.jpg"
    assert len(product_with_image.images) == 2
    
    # Тест без primary_image_url
    product_without_image = ProductPublic(
        id="test-2",
        title="Test Product 2",
        images=[]
    )
    assert product_without_image.primary_image_url is None
    assert product_without_image.images == []
    
    # Тест с None в primary_image_url
    product_none_image = ProductPublic(
        id="test-3",
        title="Test Product 3",
        images=["http://example.com/img1.jpg"],
        primary_image_url=None
    )
    assert product_none_image.primary_image_url is None
    assert len(product_none_image.images) == 1
