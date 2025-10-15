"""Celery задачи для обработки медиа"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

from ..celery_app import celery_app
from ..image_processor import image_processor
from ..media_client import get_media_client
from ..media_config import media_config
from ..db import session_scope
from sqlalchemy import MetaData, Table, text

logger = logging.getLogger(__name__)


@celery_app.task(name="src.core.tasks.media.resize_image")
def resize_image(image_url: str, entity_id: str, entity_type: str = "product") -> Dict[str, any]:
    """
    Генерирует превью для изображения и обновляет информацию в базе данных.
    
    Args:
        image_url: URL изображения для обработки
        entity_id: ID сущности (продукт или предложение)
        entity_type: Тип сущности ("product" или "offer")
    
    Returns:
        Результат обработки с информацией о созданных превью
    """
    try:
        # Парсим URL для получения пути к файлу
        parsed_url = urlparse(image_url)
        
        # Проверяем, что это наш медиа URL
        if not image_url.startswith(media_config.base_url):
            return {
                "success": False,
                "error": f"Image URL {image_url} is not from our media storage",
            }
        
        # Извлекаем путь к файлу
        base_url_parsed = urlparse(media_config.base_url)
        base_url_path = base_url_parsed.path.rstrip('/')
        file_path = parsed_url.path.replace(base_url_path, '').lstrip('/')
        
        # Определяем путь к исходному файлу
        if media_config.is_local_backend():
            source_path = Path(media_config.local_path) / file_path
        else:
            # Для S3 нужно сначала скачать файл
            return {
                "success": False,
                "error": "S3 backend not implemented for resize yet",
            }
        
        if not source_path.exists():
            return {
                "success": False,
                "error": f"Source image not found: {source_path}",
            }
        
        # Создаем директорию для превью
        thumbnails_dir = source_path.parent / "thumbnails"
        
        # Генерируем превью
        result = image_processor.generate_all_thumbnails(
            source_path, 
            thumbnails_dir,
            filename_prefix=entity_id
        )
        
        if not result["success"]:
            return {
                "success": False,
                "error": f"Failed to generate thumbnails: {', '.join(result['errors'])}",
            }
        
        # Обновляем информацию в базе данных
        thumbnail_urls = {}
        for size_name, thumb_info in result["thumbnails"].items():
            # Формируем URL превью
            thumb_path = Path(thumb_info["path"]).relative_to(Path(media_config.local_path))
            thumb_url = f"{media_config.base_url.rstrip('/')}/{thumb_path}"
            thumbnail_urls[size_name] = thumb_url
        
        # Сохраняем информацию о превью в базе данных
        # Пока что просто логируем, в будущем можно создать отдельную таблицу
        logger.info(f"Generated thumbnails for {entity_type} {entity_id}: {thumbnail_urls}")
        
        return {
            "success": True,
            "entity_id": entity_id,
            "entity_type": entity_type,
            "original_image": result["original_image"],
            "thumbnails": thumbnail_urls,
            "thumbnail_info": result["thumbnails"],
        }
        
    except Exception as e:
        logger.error(f"Error in resize_image task: {e}")
        return {
            "success": False,
            "error": str(e),
        }


@celery_app.task(name="src.core.tasks.media.process_product_images")
def process_product_images(product_id: str) -> Dict[str, any]:
    """
    Обрабатывает все изображения продукта для генерации превью.
    
    Args:
        product_id: ID продукта
    
    Returns:
        Результат обработки всех изображений продукта
    """
    try:
        results = []
        errors = []
        
        with session_scope() as s:
            md = MetaData()
            t_products = Table("products", md, autoload_with=s.bind)
            
            # Получаем изображения продукта
            product_row = s.execute(
                text("SELECT images FROM products WHERE id = :product_id"),
                {"product_id": product_id}
            ).first()
            
            if not product_row:
                return {
                    "success": False,
                    "error": f"Product {product_id} not found",
                }
            
            images_data = product_row[0]
            if not images_data:
                return {
                    "success": True,
                    "message": f"No images found for product {product_id}",
                    "processed_count": 0,
                }
            
            # Парсим JSON с изображениями
            import json
            try:
                images = json.loads(images_data) if isinstance(images_data, str) else images_data
            except (json.JSONDecodeError, TypeError):
                return {
                    "success": False,
                    "error": f"Invalid images data for product {product_id}",
                }
            
            if not isinstance(images, list):
                return {
                    "success": False,
                    "error": f"Images data is not a list for product {product_id}",
                }
            
            # Обрабатываем каждое изображение
            for i, image_url in enumerate(images):
                try:
                    result = resize_image.delay(image_url, f"{product_id}_{i}", "product")
                    results.append({
                        "image_url": image_url,
                        "task_id": result.id,
                        "status": "queued",
                    })
                except Exception as e:
                    errors.append(f"Failed to queue image {image_url}: {str(e)}")
            
            return {
                "success": len(errors) == 0,
                "product_id": product_id,
                "total_images": len(images),
                "queued_tasks": len(results),
                "errors": errors,
                "results": results,
            }
            
    except Exception as e:
        logger.error(f"Error in process_product_images task: {e}")
        return {
            "success": False,
            "error": str(e),
        }


@celery_app.task(name="src.core.tasks.media.batch_resize_images")
def batch_resize_images(entity_type: str = "product", limit: int = 10) -> Dict[str, any]:
    """
    Пакетная обработка изображений для всех сущностей.
    
    Args:
        entity_type: Тип сущности ("product" или "offer")
        limit: Максимальное количество сущностей для обработки
    
    Returns:
        Результат пакетной обработки
    """
    try:
        processed_count = 0
        errors = []
        
        with session_scope() as s:
            md = MetaData()
            
            if entity_type == "product":
                t_entities = Table("products", md, autoload_with=s.bind)
                entity_id_col = "id"
            elif entity_type == "offer":
                t_entities = Table("offers", md, autoload_with=s.bind)
                entity_id_col = "id"
            else:
                return {
                    "success": False,
                    "error": f"Invalid entity_type: {entity_type}",
                }
            
            # Получаем сущности с изображениями
            entities = s.execute(
                text(f"""
                    SELECT {entity_id_col}, images 
                    FROM {entity_type}s 
                    WHERE images IS NOT NULL AND images::text != '[]'
                    LIMIT :limit
                """),
                {"limit": limit}
            ).fetchall()
            
            for entity_row in entities:
                entity_id = entity_row[0]
                images_data = entity_row[1]
                
                try:
                    # Запускаем обработку изображений для сущности
                    if entity_type == "product":
                        result = process_product_images.delay(entity_id)
                    else:
                        # Для offers пока не реализовано
                        continue
                    
                    processed_count += 1
                    
                except Exception as e:
                    errors.append(f"Failed to process {entity_type} {entity_id}: {str(e)}")
            
            return {
                "success": len(errors) == 0,
                "entity_type": entity_type,
                "processed_count": processed_count,
                "total_found": len(entities),
                "errors": errors,
            }
            
    except Exception as e:
        logger.error(f"Error in batch_resize_images task: {e}")
        return {
            "success": False,
            "error": str(e),
        }
