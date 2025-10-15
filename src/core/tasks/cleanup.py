"""Cleanup tasks for Celery"""
from __future__ import annotations

import os
import json
from datetime import datetime, timezone
from sqlalchemy import MetaData, Table, delete, text

from ..celery_app import celery_app
from ..db import session_scope
from ..media_client import get_media_client
from ..media_config import media_config


@celery_app.task(name="src.core.tasks.cleanup.cleanup_old_carts")
def cleanup_old_carts() -> dict:
    """
    Удаляет старые корзины, которые не обновлялись больше TTL_DAYS дней.
    Возвращает количество удалённых записей.
    """
    ttl_days = int(os.getenv("CART_TTL_DAYS", "30"))
    
    try:
        with session_scope() as s:
            result = s.execute(
                text(
                    "DELETE FROM carts WHERE updated_at < (CURRENT_TIMESTAMP - INTERVAL :days || ' days')"
                ),
                {"days": ttl_days},
            )
            deleted_count = result.rowcount or 0
            return {
                "status": "success",
                "deleted_count": deleted_count,
                "ttl_days": ttl_days,
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


@celery_app.task(name="src.core.tasks.cleanup.cleanup_expired_coupons")
def cleanup_expired_coupons() -> dict:
    """
    Деактивирует истекшие купоны (где valid_until < now).
    Возвращает количество деактивированных купонов.
    """
    try:
        md = MetaData()
        with session_scope() as s:
            t_coupons = Table("coupons", md, autoload_with=s.bind)
            now = datetime.now(timezone.utc)
            
            # Обновляем active = false для истекших купонов
            result = s.execute(
                t_coupons.update()
                .where(t_coupons.c.valid_until.isnot(None))
                .where(t_coupons.c.valid_until < now)
                .where(t_coupons.c.active == True)  # noqa: E712
                .values(active=False, updated_at=now)
            )
            deactivated_count = result.rowcount or 0
            
            return {
                "status": "success",
                "deactivated_count": deactivated_count,
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


@celery_app.task(name="src.core.tasks.cleanup.cleanup_idempotency_keys")
def cleanup_idempotency_keys() -> dict:
    """
    Удаляет истекшие ключи идемпотентности.
    Возвращает количество удалённых записей.
    """
    try:
        md = MetaData()
        with session_scope() as s:
            t = Table("idempotency", md, autoload_with=s.bind)
            stmt = (
                delete(t)
                .where(t.c.expires_at.isnot(None))
                .where(t.c.expires_at < datetime.now(timezone.utc))
            )
            result = s.execute(stmt)
            deleted_count = result.rowcount or 0
            
            return {
                "status": "success",
                "deleted_count": deleted_count,
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


@celery_app.task(name="src.core.tasks.cleanup.cleanup_old_cart_items")
def cleanup_old_cart_items() -> dict:
    """
    Удаляет позиции корзин, которые связаны с несуществующими корзинами.
    Это вспомогательная задача для очистки orphaned записей.
    """
    try:
        with session_scope() as s:
            result = s.execute(
                text("""
                    DELETE FROM cart_items 
                    WHERE cart_id NOT IN (SELECT id FROM carts)
                """)
            )
            deleted_count = result.rowcount or 0
            
            return {
                "status": "success",
                "deleted_count": deleted_count,
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }



@celery_app.task(name="src.core.tasks.cleanup.cleanup_orphaned_media")
def cleanup_orphaned_media() -> dict:
    """
    Удаляет осиротевшие медиа объекты из хранилища.
    Осиротевшие объекты - это файлы, которые не привязаны ни к одному продукту или предложению.
    """
    try:
        media_client = get_media_client()
        deleted_count = 0
        errors = []
        
        with session_scope() as s:
            md = MetaData()
            # Получаем все URL медиа из продуктов
            t_products = Table("products", md, autoload_with=s.bind)
            product_media_urls = set()
            
            product_rows = s.execute(
                text("SELECT images FROM products WHERE images IS NOT NULL AND images::text != '[]'")
            ).fetchall()
            
            for row in product_rows:
                try:
                    images = json.loads(row[0]) if isinstance(row[0], str) else row[0]
                    if isinstance(images, list):
                        product_media_urls.update(images)
                except (json.JSONDecodeError, TypeError):
                    continue
            
            # Получаем все URL медиа из предложений (если есть колонка images)
            try:
                t_offers = Table("offers", md, autoload_with=s.bind)
                if 'images' in [c.name for c in t_offers.columns]:
                    offer_rows = s.execute(
                        text("SELECT images FROM offers WHERE images IS NOT NULL AND images::text != '[]'")
                    ).fetchall()
                    
                    for row in offer_rows:
                        try:
                            images = json.loads(row[0]) if isinstance(row[0], str) else row[0]
                            if isinstance(images, list):
                                product_media_urls.update(images)
                        except (json.JSONDecodeError, TypeError):
                            continue
            except Exception:
                # Колонка images может не существовать в offers
                pass
        
        # Получаем список всех объектов в хранилище
        # Для локального хранилища - сканируем файловую систему
        if media_config.is_local_backend():
            import os
            from pathlib import Path
            
            media_path = Path(media_config.local_path)
            if media_path.exists():
                for file_path in media_path.rglob("*"):
                    if file_path.is_file():
                        # Формируем URL файла
                        relative_path = file_path.relative_to(media_path)
                        file_url = f"{media_config.base_url.rstrip('/')}/{relative_path}"
                        
                        # Если файл не привязан ни к одному продукту/предложению
                        if file_url not in product_media_urls:
                            try:
                                media_client.delete_object(str(relative_path))
                                deleted_count += 1
                            except Exception as e:
                                errors.append(f"Failed to delete {relative_path}: {str(e)}")
        
        # Для S3/MinIO - получаем список объектов через API
        elif media_config.is_s3_backend():
            try:
                # Здесь нужно реализовать получение списка объектов из S3
                # Пока что пропускаем S3, так как это требует дополнительной реализации
                pass
            except Exception as e:
                errors.append(f"S3 cleanup error: {str(e)}")
        
        return {
            "status": "success",
            "deleted_count": deleted_count,
            "errors": errors,
            "backend": media_config.backend.value,
        }
        
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }
