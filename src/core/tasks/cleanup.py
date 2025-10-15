"""Cleanup tasks for Celery"""
from __future__ import annotations

import os
from datetime import datetime, timezone, timedelta
from sqlalchemy import MetaData, Table, delete, text

from ..celery_app import celery_app
from ..db import session_scope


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

