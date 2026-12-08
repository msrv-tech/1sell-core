"""Тесты для отправки OTP писем с приоритетами и синхронной отправкой"""
from __future__ import annotations

import time
import threading
from datetime import datetime, timedelta, timezone
import smtplib
import ssl
from unittest.mock import patch
import pytest
from sqlalchemy import MetaData, Table, select
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from src.core.services.email_sender import EmailSender


client = TestClient(create_app())


class TestEmailPriority:
    """Тесты для приоритетов писем"""

    def test_signup_creates_high_priority_email(self, monkeypatch):
        """Тест создания письма с высоким приоритетом при регистрации"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "priority@example.com"

        response = client.post("/api/v1/auth/signup", json={"email": email})

        assert response.status_code == 200
        with session_scope() as s:
            t = Table("email_outbox", MetaData(), autoload_with=s.bind)
            rows = (
                s.execute(select(t).where(t.c.to_email == email).order_by(t.c.created_at.desc()).limit(1))
                .mappings()
                .all()
            )
            assert rows
            last = rows[0]
            assert last["to_email"] == email
            assert last["priority"] == 1  # Высокий приоритет
            assert last["template"] == "signup_verification"

    def test_password_reset_creates_high_priority_email(self):
        """Тест создания письма с высоким приоритетом при сбросе пароля"""
        email = "reset_priority@example.com"
        
        # Создаем пользователя
        client.post("/api/v1/auth/signup", json={"email": email, "password": "test123"})
        
        # Запрашиваем сброс пароля
        response = client.post("/api/v1/auth/reset/request", json={"email": email})

        assert response.status_code == 200
        with session_scope() as s:
            t = Table("email_outbox", MetaData(), autoload_with=s.bind)
            rows = (
                s.execute(select(t).where(t.c.to_email == email).order_by(t.c.created_at.desc()).limit(1))
                .mappings()
                .all()
            )
            assert rows
            last = rows[0]
            assert last["to_email"] == email
            assert last["priority"] == 1  # Высокий приоритет
            assert last["template"] == "password_reset"


class TestSyncEmailSending:
    """Тесты для синхронной отправки писем в фоне"""

    def test_sync_send_success_marks_email_as_sent(self, monkeypatch):
        """Тест успешной синхронной отправки и пометки письма как отправленного"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "sync_success@example.com"

        # Мокаем успешную отправку
        with patch.object(EmailSender, 'send_email_sync', return_value=True):
            response = client.post("/api/v1/auth/signup", json={"email": email})
            assert response.status_code == 200

            # Ждем немного, чтобы поток успел завершиться
            time.sleep(0.5)

            with session_scope() as s:
                t = Table("email_outbox", MetaData(), autoload_with=s.bind)
                rows = (
                    s.execute(select(t).where(t.c.to_email == email).order_by(t.c.created_at.desc()).limit(1))
                    .mappings()
                    .all()
                )
                assert rows
                last = rows[0]
                # Письмо должно быть помечено как отправленное
                assert last["sent_at"] is not None

    def test_sync_send_failure_falls_back_to_queue(self, monkeypatch):
        """Тест фоллбека в очередь при неудаче синхронной отправки"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "sync_failure@example.com"

        # Мокаем неудачную отправку
        with patch.object(EmailSender, 'send_email_sync', return_value=False):
            response = client.post("/api/v1/auth/signup", json={"email": email})
            assert response.status_code == 200

            # Ждем немного, чтобы поток успел завершиться
            time.sleep(0.5)

            with session_scope() as s:
                t = Table("email_outbox", MetaData(), autoload_with=s.bind)
                rows = (
                    s.execute(select(t).where(t.c.to_email == email).order_by(t.c.created_at.desc()).limit(1))
                    .mappings()
                    .all()
                )
                assert rows
                last = rows[0]
                # Письмо должно остаться в очереди (sent_at is None)
                assert last["sent_at"] is None

    def test_sync_send_exception_falls_back_to_queue(self, monkeypatch):
        """Тест фоллбека в очередь при исключении при синхронной отправке"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "sync_exception@example.com"

        # Мокаем исключение при отправке
        with patch.object(EmailSender, 'send_email_sync', side_effect=Exception("SMTP error")):
            response = client.post("/api/v1/auth/signup", json={"email": email})
            assert response.status_code == 200

            # Ждем немного, чтобы поток успел завершиться
            time.sleep(0.5)

            with session_scope() as s:
                t = Table("email_outbox", MetaData(), autoload_with=s.bind)
                rows = (
                    s.execute(select(t).where(t.c.to_email == email).order_by(t.c.created_at.desc()).limit(1))
                    .mappings()
                    .all()
                )
                assert rows
                last = rows[0]
                # Письмо должно остаться в очереди (sent_at is None)
                assert last["sent_at"] is None

    def test_sync_send_does_not_block_response(self, monkeypatch):
        """Тест что синхронная отправка не блокирует ответ API"""
        monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
        email = "non_blocking@example.com"

        # Мокаем медленную отправку
        slow_send_called = threading.Event()

        def slow_send(*args, **kwargs):
            slow_send_called.set()
            time.sleep(2)  # Имитируем медленную отправку
            return True

        with patch.object(EmailSender, 'send_email_sync', side_effect=slow_send):
            start_time = time.time()
            response = client.post("/api/v1/auth/signup", json={"email": email})
            response_time = time.time() - start_time
            
            assert response.status_code == 200
            # Ответ должен вернуться быстро, не дожидаясь отправки
            assert response_time < 1.0  # Ответ должен быть быстрым
            
            # Проверяем, что отправка запустилась в фоне
            assert slow_send_called.wait(timeout=2.0)


class TestEmailOutboxRepository:
    """Тесты для методов EmailOutboxRepository"""

    def test_expired_links_do_not_fill_outbox_batch_or_enter_immediate_delivery(self):
        from src.core.api.auth import _send_otp_email_sync
        from src.core.repositories.email_outbox import EMAIL_LINK_TTLS, EmailOutboxRepository

        expired = []
        with session_scope() as s:
            table = Table("email_outbox", MetaData(), autoload_with=s.connection())
            outbox = EmailOutboxRepository(s)
            for template, ttl in EMAIL_LINK_TTLS.items():
                email_id = outbox.enqueue("expired@example.com", "Expired", "Old link", "ru", template, priority=1)
                s.execute(table.update().where(table.c.id == email_id).values(
                    created_at=datetime.now(timezone.utc) - ttl - timedelta(seconds=1),
                ))
                expired.append(email_id)
            valid = outbox.enqueue("active@example.com", "Active", "New code", "ru", "signup_verification", priority=1)

        with patch.object(EmailSender, "send_email_sync", return_value=True) as deliver:
            with session_scope() as s:
                outbox = EmailOutboxRepository(s)
                assert [row["id"] for row in outbox.get_pending(limit=1, priority=1)] == [valid]
                for email_id in expired:
                    _send_otp_email_sync(email_id)
                assert outbox.get_pending(limit=1, lock=True, email_id=valid)
                _send_otp_email_sync(valid)
                deliver.assert_not_called()
            _send_otp_email_sync(valid)
            _send_otp_email_sync(valid)
            deliver.assert_called_once_with("active@example.com", "Active", "New code")

    def test_get_pending_sorts_by_priority(self):
        """Тест сортировки неотправленных писем по приоритету"""
        from src.core.repositories.email_outbox import EmailOutboxRepository

        with session_scope() as s:
            email_outbox = EmailOutboxRepository(s)
            
            # Создаем письма с разными приоритетами
            email_outbox.enqueue(
                "normal@example.com",
                "Subject 1",
                "Body 1",
                "ru",
                "normal",
                priority=10,
            )
            email_outbox.enqueue(
                "high@example.com",
                "Subject 2",
                "Body 2",
                "ru",
                "high",
                priority=1,
            )
            email_outbox.enqueue(
                "normal2@example.com",
                "Subject 3",
                "Body 3",
                "ru",
                "normal2",
                priority=10,
            )
            s.commit()

            # Получаем неотправленные письма
            pending = email_outbox.get_pending(limit=10)
            
            # Высокоприоритетные должны быть первыми
            assert len(pending) >= 3
            assert pending[0]["priority"] == 1  # Высокий приоритет первый
            assert pending[0]["to_email"] == "high@example.com"

    def test_get_pending_filters_by_priority(self):
        """Тест фильтрации неотправленных писем по приоритету"""
        from src.core.repositories.email_outbox import EmailOutboxRepository

        with session_scope() as s:
            email_outbox = EmailOutboxRepository(s)
            
            # Создаем письма с разными приоритетами
            email_outbox.enqueue(
                "normal@example.com",
                "Subject 1",
                "Body 1",
                "ru",
                "normal",
                priority=10,
            )
            email_outbox.enqueue(
                "high@example.com",
                "Subject 2",
                "Body 2",
                "ru",
                "high",
                priority=1,
            )
            s.commit()

            # Получаем только высокоприоритетные
            high_priority = email_outbox.get_pending(limit=10, priority=1)
            
            assert len(high_priority) == 1
            assert high_priority[0]["priority"] == 1
            assert high_priority[0]["to_email"] == "high@example.com"

    def test_mark_as_sent_updates_sent_at(self):
        """Тест пометки письма как отправленного"""
        from src.core.repositories.email_outbox import EmailOutboxRepository

        with session_scope() as s:
            email_outbox = EmailOutboxRepository(s)
            
            email_id = email_outbox.enqueue(
                "mark_sent@example.com",
                "Subject",
                "Body",
                "ru",
                "test",
            )
            s.commit()

            # Письмо еще не отправлено
            pending = email_outbox.get_pending(limit=10)
            assert any(e["id"] == email_id for e in pending)

            # Помечаем как отправленное
            with session_scope() as s2:
                email_outbox2 = EmailOutboxRepository(s2)
                success = email_outbox2.mark_as_sent(email_id)
                s2.commit()
                assert success

            # Письмо больше не должно быть в неотправленных
            with session_scope() as s3:
                email_outbox3 = EmailOutboxRepository(s3)
                pending_after = email_outbox3.get_pending(limit=10)
                assert not any(e["id"] == email_id for e in pending_after)


class TestEmailSender:
    """Тесты для EmailSender"""

    def test_starttls_verifies_server_and_quit_failure_does_not_repeat_delivery(self, monkeypatch):
        for key, value in {"ENV": "production", "SMTP_HOST": "smtp.example.test", "SMTP_PORT": "587",
                           "SMTP_USERNAME": "sender@example.test", "SMTP_PASSWORD": "fixture", "SMTP_TLS": "true",
                           "SMTP_SSL": "false"}.items():
            monkeypatch.setenv(key, value)

        with patch("src.core.services.email_sender.smtplib.SMTP") as smtp:
            smtp.return_value.quit.side_effect = smtplib.SMTPServerDisconnected()
            assert EmailSender().send_email_sync("buyer@example.test", "Code", "Fixture body", timeout=3)
            smtp.assert_called_once_with("smtp.example.test", 587, timeout=3)
            context = smtp.return_value.starttls.call_args.kwargs["context"]
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
            assert [call[0] for call in smtp.return_value.method_calls] == ["starttls", "login", "send_message",
                                                                           "quit", "close"]

            monkeypatch.setenv("SMTP_TLS", "false")
            with pytest.raises(ValueError, match="SMTP encryption is required"):
                EmailSender().send_email_sync("buyer@example.test", "Code", "Fixture body")
            assert smtp.call_count == 1

    def test_send_email_sync_with_timeout(self):
        """Тест синхронной отправки с таймаутом"""
        import socket
        
        # Сохраняем оригинальный таймаут
        original_timeout = socket.getdefaulttimeout()
        
        try:
            email_sender = EmailSender()
            
            # Если SMTP не настроен, должен выбросить ValueError
            if not email_sender.smtp_host:
                try:
                    email_sender.send_email_sync("test@example.com", "Test", "Body", timeout=1)
                    assert False, "Should raise ValueError"
                except ValueError:
                    pass  # Ожидаемое поведение
        finally:
            # Восстанавливаем таймаут
            socket.setdefaulttimeout(original_timeout)

