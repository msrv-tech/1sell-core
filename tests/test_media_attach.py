"""Тесты для attach/delete медиа endpoints"""
from __future__ import annotations

import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.media_config import MediaBackend, media_config
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, text

client = TestClient(create_app())


@pytest.fixture(autouse=True)
def set_local_media_backend(monkeypatch, tmp_path):
    monkeypatch.setattr(media_config, "backend", MediaBackend.LOCAL)
    monkeypatch.setattr(media_config, "base_url", "http://localhost:8000/media")
    monkeypatch.setattr(media_config, "local_path", str(tmp_path))


def test_attach_media_to_product():
    """Тест привязки медиа к продукту"""
    # Очищаем данные перед тестом
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(t_products.delete().where(t_products.c.id == "test-product-attach"))
        s.commit()
    
    # Создаем тестовый продукт
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.insert().values(
                id="test-product-attach",
                external_id="ext-123",
                title="Test Product",
                images="[]"
            )
        )
        s.commit()

    # Привязываем медиа
    response = client.post(
        "/admin/media/attach",
        json={
            "entity": "product",
            "entity_id": "test-product-attach",
            "kind": "image",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 204

    # Проверяем, что изображение добавилось
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        result = s.execute(
            text("SELECT images FROM products WHERE id = 'test-product-attach'")
        ).first()
        assert result is not None
        import json
        images = json.loads(result[0])
        assert "http://example.com/image.jpg" in images


@pytest.fixture
def offer_for_media():
    identifier = uuid4().hex
    with session_scope() as session:
        session.execute(text("""
            INSERT INTO products (id, external_id, title, tenant_id)
            VALUES (:id, :id, 'Media test', current_setting('app.tenant_id'))
        """), {"id": identifier})
        session.execute(text("""
            INSERT INTO offers (id, product_id, sku, images)
            VALUES (:id, :id, :id, '["https://example.com/previous.jpg"]'::jsonb)
        """), {"id": identifier})
    try:
        yield identifier
    finally:
        with session_scope() as session:
            session.execute(text("DELETE FROM offers WHERE id = :id"), {"id": identifier})
            session.execute(text("DELETE FROM products WHERE id = :id"), {"id": identifier})


def test_attach_media_to_offer(offer_for_media):
    payload = {
        "entity": "offer", "entity_id": offer_for_media,
        "kind": "image", "url": "https://example.com/new.jpg",
    }
    for _ in range(2):
        assert client.post("/admin/media/attach", json=payload).status_code == 204
    with session_scope() as session:
        images = session.scalar(text("SELECT images FROM offers WHERE id = :id"), {"id": offer_for_media})
    assert images == ["https://example.com/previous.jpg", payload["url"]]


def test_attach_media_validation():
    """Тест валидации при привязке медиа"""
    # Неверный entity
    response = client.post(
        "/admin/media/attach",
        json={
            "entity": "invalid",
            "entity_id": "test-id",
            "kind": "image",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 422
    # Проверяем структуру ответа
    response_data = response.json()
    if "detail" in response_data:
        assert response_data["detail"]["code"] == "invalid_entity"
    else:
        # Альтернативная структура ответа
        assert "error" in response_data
        assert response_data["error"]["code"] == "invalid_entity"

    # Неверный kind
    response = client.post(
        "/admin/media/attach",
        json={
            "entity": "product",
            "entity_id": "test-id",
            "kind": "invalid",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 422
    response_data = response.json()
    if "detail" in response_data:
        assert response_data["detail"]["code"] == "invalid_kind"
    else:
        assert "error" in response_data
        assert response_data["error"]["code"] == "invalid_kind"


def test_attach_media_entity_not_found():
    """Тест привязки медиа к несуществующей сущности"""
    response = client.post(
        "/admin/media/attach",
        json={
            "entity": "product",
            "entity_id": "nonexistent-product",
            "kind": "image",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 404
    response_data = response.json()
    if "detail" in response_data:
        assert response_data["detail"]["code"] == "entity_not_found"
    else:
        assert "error" in response_data
        assert response_data["error"]["code"] == "entity_not_found"


def test_delete_media_from_product():
    """Тест удаления медиа из продукта"""
    # Очищаем данные перед тестом
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(t_products.delete().where(t_products.c.id == "test-product-delete"))
        s.commit()
    
    # Создаем тестовый продукт с изображениями
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.insert().values(
                id="test-product-delete",
                external_id="ext-789",
                title="Test Product for Delete",
                images='["http://example.com/image1.jpg", "http://example.com/image2.jpg"]'
            )
        )
        s.commit()

    # Удаляем одно изображение
    response = client.post(
        "/admin/media/delete",
        json={
            "entity": "product",
            "entity_id": "test-product-delete",
            "url": "http://example.com/image1.jpg"
        }
    )
    assert response.status_code == 204

    # Проверяем, что изображение удалилось
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        result = s.execute(
            text("SELECT images FROM products WHERE id = 'test-product-delete'")
        ).first()
        assert result is not None
        import json
        images = json.loads(result[0])
        assert "http://example.com/image1.jpg" not in images
        assert "http://example.com/image2.jpg" in images


def test_delete_media_from_offer(offer_for_media):
    payload = {
        "entity": "offer", "entity_id": offer_for_media, "url": "https://example.com/previous.jpg",
    }
    for _ in range(2):
        assert client.post("/admin/media/delete", json=payload).status_code == 204
    with session_scope() as session:
        images = session.scalar(text("SELECT images FROM offers WHERE id = :id"), {"id": offer_for_media})
    assert images == []


def test_delete_media_validation():
    """Тест валидации при удалении медиа"""
    # Неверный entity
    response = client.post(
        "/admin/media/delete",
        json={
            "entity": "invalid",
            "entity_id": "test-id",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 422
    response_data = response.json()
    if "detail" in response_data:
        assert response_data["detail"]["code"] == "invalid_entity"
    else:
        assert "error" in response_data
        assert response_data["error"]["code"] == "invalid_entity"


def test_delete_media_entity_not_found():
    """Тест удаления медиа из несуществующей сущности"""
    response = client.post(
        "/admin/media/delete",
        json={
            "entity": "product",
            "entity_id": "nonexistent-product",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 404
    response_data = response.json()
    if "detail" in response_data:
        assert response_data["detail"]["code"] == "entity_not_found"
    else:
        assert "error" in response_data
        assert response_data["error"]["code"] == "entity_not_found"


def test_attach_duplicate_url():
    """Тест привязки дублирующегося URL"""
    # Очищаем данные перед тестом
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(t_products.delete().where(t_products.c.id == "test-product-duplicate"))
        s.commit()
    
    # Создаем тестовый продукт
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        s.execute(
            t_products.insert().values(
                id="test-product-duplicate",
                external_id="ext-duplicate",
                title="Test Product Duplicate",
                images='["http://example.com/image.jpg"]'
            )
        )
        s.commit()

    # Пытаемся привязать тот же URL
    response = client.post(
        "/admin/media/attach",
        json={
            "entity": "product",
            "entity_id": "test-product-duplicate",
            "kind": "image",
            "url": "http://example.com/image.jpg"
        }
    )
    assert response.status_code == 204  # Должно пройти без ошибки

    # Проверяем, что URL не дублировался
    with session_scope() as s:
        t_products = Table("products", MetaData(), autoload_with=s.bind)
        result = s.execute(
            text("SELECT images FROM products WHERE id = 'test-product-duplicate'")
        ).first()
        assert result is not None
        import json
        images = json.loads(result[0])
        assert images.count("http://example.com/image.jpg") == 1
