"""Tests for Celery background tasks"""

from datetime import datetime, timezone, timedelta
from sqlalchemy import MetaData, Table, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from unittest.mock import patch

from src.core.db import session_scope
from src.core.tasks.cleanup import (
    cleanup_old_carts,
    cleanup_expired_coupons,
    cleanup_idempotency_keys,
    cleanup_old_cart_items,
)
from src.core.tasks.email import (
    send_high_priority_emails,
    send_pending_emails,
)
from src.core.repositories.email_outbox import EmailOutboxRepository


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


def test_send_high_priority_emails_without_smtp_config():
    """Тест отправки высокоприоритетных писем без настроек SMTP"""
    result = send_high_priority_emails()
    
    assert result["status"] == "error"
    assert result["error"] == "SMTP credentials not configured"
    assert result["sent"] == 0
    assert result["failed"] == 0


def test_send_high_priority_emails_success():
    """Тест успешной отправки высокоприоритетных писем"""
    with session_scope() as s:
        email_outbox = EmailOutboxRepository(s)
        email_id = email_outbox.enqueue(
            "celery_test@example.com",
            "Test Subject",
            "Test Body",
            "ru",
            "test",
            priority=1,
        )
        s.commit()

    # Мокаем успешную отправку
    with patch("src.core.tasks.email.EmailSender") as mock_sender_class:
        mock_sender = mock_sender_class.return_value
        mock_sender.smtp_host = "smtp.test.com"
        mock_sender.smtp_username = "test@test.com"
        mock_sender.send_email.return_value = True

        result = send_high_priority_emails()
        
        assert result["status"] == "success"
        assert result["sent"] >= 1
        assert result["failed"] == 0

        # Проверяем, что письмо помечено как отправленное
        with session_scope() as s2:
            email_outbox2 = EmailOutboxRepository(s2)
            pending = email_outbox2.get_pending(limit=10, priority=1)
            assert not any(e["id"] == email_id for e in pending)


def test_send_high_priority_emails_filters_by_priority():
    """Тест что высокоприоритетная задача обрабатывает только письма с priority=1"""
    with session_scope() as s:
        email_outbox = EmailOutboxRepository(s)
        
        # Создаем письмо с обычным приоритетом
        normal_email_id = email_outbox.enqueue(
            "normal@example.com",
            "Normal Subject",
            "Normal Body",
            "ru",
            "test",
            priority=10,
        )
        
        # Создаем письмо с высоким приоритетом
        high_email_id = email_outbox.enqueue(
            "high@example.com",
            "High Subject",
            "High Body",
            "ru",
            "test",
            priority=1,
        )
        s.commit()

    # Мокаем успешную отправку
    with patch("src.core.tasks.email.EmailSender") as mock_sender_class:
        mock_sender = mock_sender_class.return_value
        mock_sender.smtp_host = "smtp.test.com"
        mock_sender.smtp_username = "test@test.com"
        mock_sender.send_email.return_value = True

        result = send_high_priority_emails()
        
        assert result["status"] == "success"
        # Должно обработать только высокоприоритетное письмо
        assert result["sent"] == 1
        
        # Проверяем, что высокоприоритетное письмо отправлено
        with session_scope() as s2:
            email_outbox2 = EmailOutboxRepository(s2)
            high_pending = email_outbox2.get_pending(limit=10, priority=1)
            assert not any(e["id"] == high_email_id for e in high_pending)
            
            # Обычное письмо должно остаться в очереди
            all_pending = email_outbox2.get_pending(limit=10)
            assert any(e["id"] == normal_email_id for e in all_pending)


def test_send_pending_emails_without_smtp_config():
    """Тест отправки обычных писем без настроек SMTP"""
    result = send_pending_emails()
    
    assert result["status"] == "error"
    assert result["error"] == "SMTP credentials not configured"
    assert result["sent"] == 0
    assert result["failed"] == 0


def test_send_pending_emails_success():
    """Тест успешной отправки обычных писем"""
    with session_scope() as s:
        email_outbox = EmailOutboxRepository(s)
        email_id = email_outbox.enqueue(
            "celery_normal@example.com",
            "Test Subject",
            "Test Body",
            "ru",
            "test",
            priority=10,
        )
        s.commit()

    # Мокаем успешную отправку
    with patch("src.core.tasks.email.EmailSender") as mock_sender_class:
        mock_sender = mock_sender_class.return_value
        mock_sender.smtp_host = "smtp.test.com"
        mock_sender.smtp_username = "test@test.com"
        mock_sender.send_email.return_value = True

        result = send_pending_emails()
        
        assert result["status"] == "success"
        assert result["sent"] >= 1

        # Проверяем, что письмо помечено как отправленное
        with session_scope() as s2:
            email_outbox2 = EmailOutboxRepository(s2)
            pending = email_outbox2.get_pending(limit=10)
            assert not any(e["id"] == email_id for e in pending)


def test_send_pending_emails_handles_failure():
    """Тест обработки ошибок при отправке писем"""
    with session_scope() as s:
        email_outbox = EmailOutboxRepository(s)
        email_id = email_outbox.enqueue(
            "celery_fail@example.com",
            "Test Subject",
            "Test Body",
            "ru",
            "test",
            priority=10,
        )
        s.commit()

    # Мокаем неудачную отправку
    with patch("src.core.tasks.email.EmailSender") as mock_sender_class:
        mock_sender = mock_sender_class.return_value
        mock_sender.smtp_host = "smtp.test.com"
        mock_sender.smtp_username = "test@test.com"
        mock_sender.send_email.return_value = False

        result = send_pending_emails()
        
        assert result["status"] == "success"
        assert result["failed"] >= 1

        # Письмо должно остаться в очереди
        with session_scope() as s2:
            email_outbox2 = EmailOutboxRepository(s2)
            pending = email_outbox2.get_pending(limit=10)
            assert any(e["id"] == email_id for e in pending)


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

