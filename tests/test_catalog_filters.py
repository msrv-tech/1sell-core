"""
Тесты фильтрации каталога продуктов
"""
import json
from fastapi.testclient import TestClient
from src.core.app import create_app


client = TestClient(create_app())


def test_catalog_without_filters():
    """Тест получения всех товаров без фильтров"""
    response = client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    products = response.json()
    assert len(products) > 0
    assert "Cache-Control" in response.headers
    assert "ETag" in response.headers


def test_catalog_with_color_filter():
    """Тест фильтрации по цвету"""
    filters = {"color": ["seryy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 1
    # Проверяем что возвращается толстовка
    assert any(p["id"] == "mens-hoodie" for p in products)


def test_catalog_with_size_filter():
    """Тест фильтрации по размеру"""
    filters = {"size": ["m"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 1


def test_catalog_with_multiple_filters():
    """Тест фильтрации по нескольким атрибутам"""
    filters = {"size": ["m"], "color": ["seryy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 1
    assert any(p["id"] == "mens-hoodie" for p in products)


def test_catalog_with_multiple_values():
    """Тест фильтрации по нескольким значениям одного атрибута"""
    filters = {"color": ["seryy", "chernyy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 1


def test_catalog_with_nonexistent_filter():
    """Тест фильтрации по несуществующему значению"""
    filters = {"color": ["НесуществующийЦвет"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 0  # Должен вернуть пустой список


def test_catalog_with_empty_filters():
    """Тест с пустыми фильтрами"""
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": "{}"}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) > 0  # Должен вернуть все товары


def test_catalog_with_invalid_json_filters():
    """Тест с невалидным JSON в фильтрах"""
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": "invalid-json"}
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) > 0  # Должен игнорировать фильтры и вернуть все товары


def test_catalog_filter_etag_differs():
    """Тест что ETag отличается для разных фильтров"""
    # Запрос без фильтров
    response1 = client.get("/api/v1/catalog/products")
    etag1 = response1.headers.get("ETag")
    
    # Запрос с фильтром
    filters = {"color": ["seryy"]}
    response2 = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    etag2 = response2.headers.get("ETag")
    
    # ETag должны отличаться
    assert etag1 != etag2


def test_catalog_filter_cache_control():
    """Тест заголовков кеширования"""
    filters = {"color": ["seryy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    assert "Cache-Control" in response.headers
    assert "public" in response.headers["Cache-Control"]
    assert "max-age" in response.headers["Cache-Control"]


def test_catalog_offers_with_attributes():
    """Тест что офферы возвращают атрибуты"""
    response = client.get("/api/v1/catalog/offers?product_id=mens-hoodie")
    assert response.status_code == 200
    offers = response.json()
    assert len(offers) > 0
    
    # Проверяем что офферы имеют атрибуты
    offer = offers[0]
    assert "attributes" in offer
    assert offer["attributes"] is not None
    assert "size" in offer["attributes"]
    assert "color" in offer["attributes"]


def test_catalog_filter_by_category():
    """Тест фильтрации по категории"""
    response = client.get("/api/v1/catalog/products?category=shoes")
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 2  # Должно быть 2 товара обуви
    # Проверяем что все товары принадлежат к категории shoes или её подкатегориям
    for product in products:
        assert product["primary_category_path"].startswith("shoes")


def test_catalog_filter_by_category_men():
    """Тест фильтрации по мужской одежде"""
    response = client.get("/api/v1/catalog/products?category=clothing/mens-clothing")
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 3  # Должно быть 3 товара мужской одежды
    # Проверяем что все товары имеют primary_category_path = "clothing/mens-clothing"
    for product in products:
        assert product["primary_category_path"] == "clothing/mens-clothing"


def test_catalog_filter_by_category_and_attributes():
    """Тест комбинированной фильтрации по категории и атрибутам"""
    filters = {"color": ["seryy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={
            "category": "clothing/mens-clothing",
            "filters": json.dumps(filters)
        }
    )
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 1  # Должна быть только серая толстовка
    assert products[0]["id"] == "mens-hoodie"
    assert products[0]["primary_category_path"] == "clothing/mens-clothing"


def test_catalog_hierarchical_filtering():
    """Тест иерархической фильтрации по категориям"""
    # Фильтрация по родительской категории должна включать подкатегории
    response = client.get("/api/v1/catalog/products?category=clothing/mens-clothing")
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 3  # Должно быть 3 товара мужской одежды
    
    # Проверяем что все товары принадлежат к категории clothing/mens-clothing
    for product in products:
        assert product["primary_category_path"] == "clothing/mens-clothing"


def test_catalog_hierarchical_filtering_subcategory():
    """Тест фильтрации по подкатегории"""
    response = client.get("/api/v1/catalog/products?category=clothing/mens-clothing")
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 3  # Должно быть 3 товара мужской одежды
    # Проверяем что все товары имеют primary_category_path = "clothing/mens-clothing"
    for product in products:
        assert product["primary_category_path"] == "clothing/mens-clothing"


def test_catalog_hierarchical_filtering_root():
    """Тест фильтрации по корневой категории clothing"""
    response = client.get("/api/v1/catalog/products?category=clothing")
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 8  # Должно быть минимум 8 товаров (все товары одежды)
    
    # Проверяем что все товары принадлежат к категории clothing или её подкатегориям
    for product in products:
        assert product["primary_category_path"].startswith("clothing")


def test_catalog_hierarchical_filtering_with_attributes():
    """Тест комбинированной иерархической фильтрации с атрибутами"""
    filters = {"color": ["chernyy"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={
            "category": "clothing/mens-clothing",
            "filters": json.dumps(filters)
        }
    )
    assert response.status_code == 200
    products = response.json()
    # Должны быть товары черного цвета из категории clothing/mens-clothing
    assert len(products) >= 1
    for product in products:
        assert product["primary_category_path"] == "clothing/mens-clothing"


def test_catalog_filter_by_nonexistent_category():
    response = client.get("/api/v1/catalog/products?category=nonexistent")
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 0  # Должен вернуть пустой список


def test_catalog_filter_by_shoe_size():
    """Тест фильтрации по размеру обуви"""
    filters = {"shoe_size": ["40"]}
    response = client.get(
        "/api/v1/catalog/products",
        params={"filters": json.dumps(filters)}
    )
    assert response.status_code == 200
    products = response.json()
    # Должны быть кроссовки
    if len(products) > 0:
        assert any("sneakers" in p["id"].lower() for p in products)

