"""Тесты для Catalog API версии 0.1.12"""
from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, text

client = TestClient(create_app())


def test_catalog_products_v012_structure():
    """Тест структуры ProductPublic согласно контракту 0.1.12"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    # Проверяем структуру первого продукта
    if products:
        product = products[0]
        required_fields = ["id", "title"]
        optional_fields = ["external_id", "brand", "category", "updated_at", "min_price", "primary_image_url"]
        
        # Проверяем обязательные поля
        for field in required_fields:
            assert field in product, f"Missing required field: {field}"
        
        # Проверяем опциональные поля (должны присутствовать, но могут быть null)
        for field in optional_fields:
            assert field in product, f"Missing optional field: {field}"
        
        # Проверяем, что нет старых полей
        assert "images" not in product, "images should not be in ProductPublic v0.1.12"


def test_catalog_products_with_brand_category():
    """Тест ProductPublic с brand и category"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Добавляем brand и category к продукту
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.update()
            .where(t_products.c.id == "p-100")
            .values(
                brand="Test Brand",
                category="Electronics",
                images=json.dumps(['http://localhost:8000/media/p100_img1.jpg'])
            )
        )
        s.commit()

    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()

    product_100 = next((p for p in products if p["id"] == "p-100"), None)
    assert product_100 is not None
    assert product_100["brand"] == "Test Brand"
    assert product_100["category"] == "Electronics"
    assert product_100["primary_image_url"] == "http://localhost:8000/media/p100_img1.jpg"


def test_catalog_offers_v012_structure():
    """Тест структуры OfferPublic согласно контракту 0.1.12"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    response = client.get("/api/v1/catalog/offers")
    assert response.status_code == 200
    offers = response.json()

    # Проверяем структуру первого предложения
    if offers:
        offer = offers[0]
        required_fields = ["id", "product_id", "sku"]
        optional_fields = ["updated_at", "price", "images", "videos"]
        
        # Проверяем обязательные поля
        for field in required_fields:
            assert field in offer, f"Missing required field: {field}"
        
        # Проверяем опциональные поля
        for field in optional_fields:
            assert field in offer, f"Missing optional field: {field}"
        
        # Проверяем типы массивов
        assert isinstance(offer["images"], list), "images should be a list"
        assert isinstance(offer["videos"], list), "videos should be a list"


def test_catalog_offers_with_images_videos():
    """Тест OfferPublic с images и videos"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Добавляем images и videos к предложению
    with session_scope() as s:
        t_offers = Table("offers", MetaData(), autoload_with=s.bind)
        s.execute(
            t_offers.update()
            .where(t_offers.c.id == "p-100-s")
            .values(
                images=json.dumps([
                    'http://localhost:8000/media/offer_img1.jpg',
                    'http://localhost:8000/media/offer_img2.jpg'
                ]),
                videos=json.dumps([
                    'https://youtube.com/watch?v=test1',
                    'https://vimeo.com/test2'
                ])
            )
        )
        s.commit()

    response = client.get("/api/v1/catalog/offers")
    assert response.status_code == 200
    offers = response.json()

    offer_100_s = next((o for o in offers if o["id"] == "p-100-s"), None)
    assert offer_100_s is not None
    assert len(offer_100_s["images"]) == 2
    assert offer_100_s["images"][0] == "http://localhost:8000/media/offer_img1.jpg"
    assert offer_100_s["images"][1] == "http://localhost:8000/media/offer_img2.jpg"
    assert len(offer_100_s["videos"]) == 2
    assert offer_100_s["videos"][0] == "https://youtube.com/watch?v=test1"
    assert offer_100_s["videos"][1] == "https://vimeo.com/test2"


def test_catalog_offers_empty_media():
    """Тест OfferPublic с пустыми images и videos"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Устанавливаем пустые массивы
    with session_scope() as s:
        t_offers = Table("offers", MetaData(), autoload_with=s.bind)
        s.execute(
            t_offers.update()
            .where(t_offers.c.id == "p-100-s")
            .values(
                images=json.dumps([]),
                videos=json.dumps([])
            )
        )
        s.commit()

    response = client.get("/api/v1/catalog/offers")
    assert response.status_code == 200
    offers = response.json()

    offer_100_s = next((o for o in offers if o["id"] == "p-100-s"), None)
    assert offer_100_s is not None
    assert offer_100_s["images"] == []
    assert offer_100_s["videos"] == []


def test_catalog_offers_invalid_json():
    """Тест обработки некорректного JSON в images/videos"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Устанавливаем некорректный JSON
    with session_scope() as s:
        t_offers = Table("offers", MetaData(), autoload_with=s.bind)
        s.execute(
            t_offers.update()
            .where(t_offers.c.id == "p-100-s")
            .values(
                images="invalid json",
                videos="also invalid"
            )
        )
        s.commit()

    response = client.get("/api/v1/catalog/offers")
    assert response.status_code == 200
    offers = response.json()

    offer_100_s = next((o for o in offers if o["id"] == "p-100-s"), None)
    assert offer_100_s is not None
    assert offer_100_s["images"] == []
    assert offer_100_s["videos"] == []


def test_catalog_caching_headers():
    """Тест заголовков кеширования"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Тестируем кеширование для продуктов
    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers
    assert response.headers["Cache-Control"] == "public, max-age=60"
    assert response.headers["ETag"].startswith('"')
    assert response.headers["ETag"].endswith('"')

    # Тестируем кеширование для предложений
    response = client.get("/api/v1/catalog/offers")
    assert response.status_code == 200
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers
    assert response.headers["Cache-Control"] == "public, max-age=60"
    assert response.headers["ETag"].startswith('"')
    assert response.headers["ETag"].endswith('"')


def test_catalog_etag_consistency():
    """Тест консистентности ETag"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Получаем ETag несколько раз
    response1 = client.get("/api/v1/catalog/products")
    etag1 = response1.headers["ETag"]
    
    response2 = client.get("/api/v1/catalog/products")
    etag2 = response2.headers["ETag"]
    
    # ETag должен быть одинаковым для одинаковых данных
    assert etag1 == etag2, "ETag should be consistent for same data"


def test_catalog_search_with_caching():
    """Тест поиска с кешированием"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Тестируем поиск
    response = client.get("/api/v1/catalog/products?q=Product")
    assert response.status_code == 200
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers
    
    # Проверяем, что найденные продукты имеют правильную структуру
    products = response.json()
    for product in products:
        assert "id" in product
        assert "title" in product
        assert "primary_image_url" in product


def test_catalog_offers_filter_with_caching():
    """Тест фильтрации предложений с кешированием"""
    # Очищаем и засеиваем данные
    client.post("/dev/seed")

    # Тестируем фильтрацию по product_id
    response = client.get("/api/v1/catalog/offers?product_id=p-100")
    assert response.status_code == 200
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers
    
    # Проверяем, что все предложения принадлежат указанному продукту
    offers = response.json()
    for offer in offers:
        assert offer["product_id"] == "p-100"
        assert "images" in offer
        assert "videos" in offer


def test_product_public_model_validation_v012():
    """Тест валидации модели ProductPublic v0.1.12"""
    from src.core.models.catalog import ProductPublic
    
    # Тест с полными данными
    product_full = ProductPublic(
        id="test-1",
        title="Test Product",
        brand="Test Brand",
        category="Electronics",
        primary_image_url="http://example.com/img.jpg"
    )
    assert product_full.brand == "Test Brand"
    assert product_full.category == "Electronics"
    assert product_full.primary_image_url == "http://example.com/img.jpg"
    
    # Тест с минимальными данными
    product_minimal = ProductPublic(
        id="test-2",
        title="Test Product 2"
    )
    assert product_minimal.brand is None
    assert product_minimal.category is None
    assert product_minimal.primary_image_url is None


def test_offer_public_model_validation_v012():
    """Тест валидации модели OfferPublic v0.1.12"""
    from src.core.models.catalog import OfferPublic
    
    # Тест с полными данными
    offer_full = OfferPublic(
        id="offer-1",
        product_id="product-1",
        sku="SKU-001",
        images=["http://example.com/img1.jpg", "http://example.com/img2.jpg"],
        videos=["https://youtube.com/watch?v=test"]
    )
    assert len(offer_full.images) == 2
    assert len(offer_full.videos) == 1
    assert offer_full.images[0] == "http://example.com/img1.jpg"
    assert offer_full.videos[0] == "https://youtube.com/watch?v=test"
    
    # Тест с минимальными данными
    offer_minimal = OfferPublic(
        id="offer-2",
        product_id="product-2",
        sku="SKU-002"
    )
    assert offer_minimal.images == []
    assert offer_minimal.videos == []
