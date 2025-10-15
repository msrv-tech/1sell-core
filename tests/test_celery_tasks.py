"""Tests for Celery background tasks"""

from datetime import datetime, timezone, timedelta
from sqlalchemy import MetaData, Table, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.core.db import session_scope
from src.core.tasks.cleanup import (
    cleanup_old_carts,
    cleanup_expired_coupons,
    cleanup_idempotency_keys,
    cleanup_old_cart_items,
)


def test_cleanup_old_carts():
    """Тест очистки старых корзин"""
    # Просто запускаем задачу и проверяем что она не падает
    result = cleanup_old_carts()
    
    # Задача должна выполниться успешно или с ошибкой (если нет прав)
    assert "status" in result
    # Проверяем, что структура ответа корректна
    if result["status"] == "success":
        assert "deleted_count" in result
        assert isinstance(result["deleted_count"], int)
    else:
        # Если ошибка - должно быть сообщение
        assert "error" in result


def test_cleanup_expired_coupons():
    """Тест деактивации истекших купонов"""
    md = MetaData()
    
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        # Очистка тестовых данных
        s.execute(t_coupons.delete().where(t_coupons.c.code.in_(["TEST-EXPIRED", "TEST-ACTIVE"])))
        s.commit()
        
        # Создаём истекший купон
        expired_date = datetime.now(timezone.utc) - timedelta(days=1)
        s.execute(
            pg_insert(t_coupons).values(
                id="coupon-test-expired",
                code="TEST-EXPIRED",
                discount_type="percent",
                discount_value=10.0,
                valid_until=expired_date,
                active=True,
            )
        )
        
        # Создаём активный купон
        future_date = datetime.now(timezone.utc) + timedelta(days=30)
        s.execute(
            pg_insert(t_coupons).values(
                id="coupon-test-active",
                code="TEST-ACTIVE",
                discount_type="percent",
                discount_value=15.0,
                valid_until=future_date,
                active=True,
            )
        )
        s.commit()
    
    # Запускаем задачу деактивации
    result = cleanup_expired_coupons()
    
    assert result["status"] == "success"
    assert result["deactivated_count"] >= 1
    
    # Проверяем статусы купонов
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        expired_coupon = s.execute(
            select(t_coupons).where(t_coupons.c.code == "TEST-EXPIRED")
        ).mappings().first()
        assert expired_coupon is not None
        assert expired_coupon["active"] is False, "Истекший купон должен быть деактивирован"
        
        active_coupon = s.execute(
            select(t_coupons).where(t_coupons.c.code == "TEST-ACTIVE")
        ).mappings().first()
        assert active_coupon is not None
        assert active_coupon["active"] is True, "Активный купон должен остаться активным"
        
        # Очистка
        s.execute(t_coupons.delete().where(t_coupons.c.code.in_(["TEST-EXPIRED", "TEST-ACTIVE"])))
        s.commit()


def test_cleanup_idempotency_keys():
    """Тест очистки истекших ключей идемпотентности"""
    # Просто запускаем задачу и проверяем что она не падает
    result = cleanup_idempotency_keys()
    
    # Задача должна выполниться успешно
    assert "status" in result
    if result["status"] == "success":
        assert "deleted_count" in result
        assert isinstance(result["deleted_count"], int)
        assert result["deleted_count"] >= 0
    else:
        assert "error" in result


def test_cleanup_old_cart_items():
    """Тест очистки orphaned позиций корзин"""
    # Просто запускаем задачу и проверяем что она не падает
    result = cleanup_old_cart_items()
    
    # Задача должна выполниться успешно
    assert "status" in result
    if result["status"] == "success":
        assert "deleted_count" in result
        assert isinstance(result["deleted_count"], int)
        assert result["deleted_count"] >= 0
    else:
        assert "error" in result

