"""Тесты для ресайз воркера"""
from __future__ import annotations

import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from src.core.tasks.media import resize_image, process_product_images, batch_resize_images
from src.core.image_processor import image_processor
from src.core.media_config import MediaBackend, media_config


@pytest.fixture(autouse=True)
def set_local_media_backend():
    """Устанавливаем локальный бэкенд для тестов"""
    original_backend = media_config.backend
    original_base_url = media_config.base_url
    original_local_path = media_config.local_path

    media_config.backend = MediaBackend.LOCAL
    media_config.base_url = "http://localhost:8000/media"
    media_config.local_path = "/tmp/test_media_resize"
    
    # Создаем тестовую директорию
    Path(media_config.local_path).mkdir(parents=True, exist_ok=True)

    yield

    # Очистка после тестов
    import shutil
    if Path(media_config.local_path).exists():
        shutil.rmtree(media_config.local_path)

    media_config.backend = original_backend
    media_config.base_url = original_base_url
    media_config.local_path = original_local_path


def test_resize_image_success():
    """Тест успешного ресайза изображения"""
    # Создаем тестовое изображение
    media_path = Path(media_config.local_path)
    test_image_path = media_path / "test.jpg"
    
    # Создаем простое тестовое изображение
    from PIL import Image
    test_img = Image.new('RGB', (800, 600), color='red')
    test_img.save(test_image_path, 'JPEG')
    
    # Тестируем ресайз
    result = resize_image(
        image_url=f"{media_config.base_url}/test.jpg",
        entity_id="test-product",
        entity_type="product"
    )
    
    assert result["success"] is True
    assert result["entity_id"] == "test-product"
    assert result["entity_type"] == "product"
    assert "thumbnails" in result
    assert "small" in result["thumbnails"]
    assert "medium" in result["thumbnails"]
    assert "large" in result["thumbnails"]


def test_resize_image_not_our_url():
    """Тест ресайза с URL не из нашего хранилища"""
    result = resize_image(
        image_url="http://external-site.com/image.jpg",
        entity_id="test-product",
        entity_type="product"
    )
    
    assert result["success"] is False
    assert "not from our media storage" in result["error"]


def test_resize_image_file_not_found():
    """Тест ресайза несуществующего файла"""
    result = resize_image(
        image_url=f"{media_config.base_url}/nonexistent.jpg",
        entity_id="test-product",
        entity_type="product"
    )
    
    assert result["success"] is False
    assert "Source image not found" in result["error"]


def test_process_product_images_success():
    """Тест обработки изображений продукта"""
    # Создаем тестовые изображения
    media_path = Path(media_config.local_path)
    test_image1 = media_path / "product1_img1.jpg"
    test_image2 = media_path / "product1_img2.jpg"
    
    from PIL import Image
    Image.new('RGB', (800, 600), color='red').save(test_image1, 'JPEG')
    Image.new('RGB', (800, 600), color='blue').save(test_image2, 'JPEG')
    
    # Мокаем базу данных
    with patch('src.core.tasks.media.session_scope') as mock_session_scope:
        mock_session = MagicMock()
        mock_session_scope.return_value.__enter__.return_value = mock_session
        
        # Мокаем результат запроса
        mock_session.execute.return_value.first.return_value = (
            json.dumps([
                f"{media_config.base_url}/product1_img1.jpg",
                f"{media_config.base_url}/product1_img2.jpg"
            ]),
        )
        
        # Мокаем resize_image.delay
        with patch('src.core.tasks.media.resize_image.delay') as mock_delay:
            mock_task = MagicMock()
            mock_task.id = "task-123"
            mock_delay.return_value = mock_task
            
            result = process_product_images("product-1")
            
            assert result["success"] is True
            assert result["product_id"] == "product-1"
            assert result["total_images"] == 2
            assert result["queued_tasks"] == 2
            assert len(result["errors"]) == 0
            assert len(result["results"]) == 2


def test_process_product_images_not_found():
    """Тест обработки несуществующего продукта"""
    with patch('src.core.tasks.media.session_scope') as mock_session_scope:
        mock_session = MagicMock()
        mock_session_scope.return_value.__enter__.return_value = mock_session
        
        # Мокаем результат запроса - продукт не найден
        mock_session.execute.return_value.first.return_value = None
        
        result = process_product_images("nonexistent-product")
        
        assert result["success"] is False
        assert "not found" in result["error"]


def test_process_product_images_no_images():
    """Тест обработки продукта без изображений"""
    with patch('src.core.tasks.media.session_scope') as mock_session_scope:
        mock_session = MagicMock()
        mock_session_scope.return_value.__enter__.return_value = mock_session
        
        # Мокаем результат запроса - нет изображений
        mock_session.execute.return_value.first.return_value = (None,)
        
        result = process_product_images("product-no-images")
        
        assert result["success"] is True
        assert result["processed_count"] == 0
        assert "No images found" in result["message"]


def test_process_product_images_invalid_json():
    """Тест обработки продукта с некорректным JSON"""
    with patch('src.core.tasks.media.session_scope') as mock_session_scope:
        mock_session = MagicMock()
        mock_session_scope.return_value.__enter__.return_value = mock_session
        
        # Мокаем результат запроса с некорректным JSON
        mock_session.execute.return_value.first.return_value = ("invalid json",)
        
        result = process_product_images("product-invalid-json")
        
        assert result["success"] is False
        assert "Invalid images data" in result["error"]


def test_batch_resize_images_success():
    """Тест пакетной обработки изображений"""
    with patch('src.core.tasks.media.session_scope') as mock_session_scope:
        mock_session = MagicMock()
        mock_session_scope.return_value.__enter__.return_value = mock_session
        
        # Мокаем результат запроса - продукты с изображениями
        mock_session.execute.return_value.fetchall.return_value = [
            ("product-1", json.dumps([f"{media_config.base_url}/img1.jpg"])),
            ("product-2", json.dumps([f"{media_config.base_url}/img2.jpg"])),
        ]
        
        # Мокаем process_product_images.delay
        with patch('src.core.tasks.media.process_product_images.delay') as mock_delay:
            mock_task = MagicMock()
            mock_task.id = "task-123"
            mock_delay.return_value = mock_task
            
            result = batch_resize_images("product", limit=10)
            
            assert result["success"] is True
            assert result["entity_type"] == "product"
            assert result["processed_count"] == 2
            assert result["total_found"] == 2
            assert len(result["errors"]) == 0


def test_batch_resize_images_invalid_entity_type():
    """Тест пакетной обработки с неверным типом сущности"""
    result = batch_resize_images("invalid_type", limit=10)
    
    assert result["success"] is False
    assert "Invalid entity_type" in result["error"]


def test_image_processor_validation():
    """Тест валидации изображения"""
    # Создаем тестовое изображение
    media_path = Path(media_config.local_path)
    test_image_path = media_path / "test.jpg"
    
    from PIL import Image
    test_img = Image.new('RGB', (800, 600), color='red')
    test_img.save(test_image_path, 'JPEG')
    
    # Тестируем валидацию
    result = image_processor.validate_image(test_image_path)
    
    assert result["valid"] is True
    assert result["format"] == "JPEG"
    assert result["size"] == (800, 600)
    assert result["mode"] == "RGB"


def test_image_processor_invalid_file():
    """Тест валидации несуществующего файла"""
    media_path = Path(media_config.local_path)
    invalid_path = media_path / "nonexistent.jpg"
    
    result = image_processor.validate_image(invalid_path)
    
    assert result["valid"] is False
    assert "error" in result


def test_image_processor_generate_thumbnail():
    """Тест генерации превью"""
    # Создаем тестовое изображение
    media_path = Path(media_config.local_path)
    test_image_path = media_path / "test.jpg"
    thumbnail_path = media_path / "test_thumb.jpg"
    
    from PIL import Image
    test_img = Image.new('RGB', (800, 600), color='red')
    test_img.save(test_image_path, 'JPEG')
    
    # Генерируем превью
    result = image_processor.generate_thumbnail(
        test_image_path, 
        (150, 150), 
        thumbnail_path
    )
    
    assert result["success"] is True
    assert thumbnail_path.exists()
    assert result["size"] == (150, 150)
    assert result["file_size"] > 0


def test_image_processor_generate_all_thumbnails():
    """Тест генерации всех размеров превью"""
    # Создаем тестовое изображение
    media_path = Path(media_config.local_path)
    test_image_path = media_path / "test.jpg"
    thumbnails_dir = media_path / "thumbnails"
    
    from PIL import Image
    test_img = Image.new('RGB', (800, 600), color='red')
    test_img.save(test_image_path, 'JPEG')
    
    # Генерируем все превью
    result = image_processor.generate_all_thumbnails(
        test_image_path, 
        thumbnails_dir,
        filename_prefix="test"
    )
    
    assert result["success"] is True
    assert "small" in result["thumbnails"]
    assert "medium" in result["thumbnails"]
    assert "large" in result["thumbnails"]
    assert len(result["errors"]) == 0
    
    # Проверяем, что файлы созданы
    assert (thumbnails_dir / "test_small.jpg").exists()
    assert (thumbnails_dir / "test_medium.jpg").exists()
    assert (thumbnails_dir / "test_large.jpg").exists()
