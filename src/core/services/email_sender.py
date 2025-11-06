"""Email sending service via SMTP"""
from __future__ import annotations

import os
import smtplib
import ssl
import socket
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional


class EmailSender:
    """Сервис для отправки писем через SMTP"""

    def __init__(self) -> None:
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "465"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.mail_from = os.getenv("MAIL_FROM", "")
        self.smtp_tls = os.getenv("SMTP_TLS", "False").lower() == "true"
        self.smtp_ssl = os.getenv("SMTP_SSL", "False").lower() == "true"

    def send_email_sync(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        timeout: int = 3,
    ) -> bool:
        """
        Отправляет письмо синхронно через SMTP с таймаутом
        
        Args:
            to_email: Адрес получателя
            subject: Тема письма
            body: Текст письма (plain text)
            html_body: HTML версия письма (опционально)
            timeout: Таймаут в секундах (по умолчанию 3 секунды)
            
        Returns:
            True если письмо отправлено успешно, False в противном случае
        """
        if not self.smtp_host or not self.smtp_username or not self.smtp_password:
            raise ValueError("SMTP credentials not configured")

        # Сохраняем текущий таймаут и устанавливаем новый
        old_timeout = socket.getdefaulttimeout()
        server = None
        
        try:
            # Устанавливаем таймаут для всех операций
            socket.setdefaulttimeout(timeout)
            
            # Создаем сообщение
            if html_body:
                msg = MIMEMultipart("alternative")
                msg.attach(MIMEText(body, "plain", "utf-8"))
                msg.attach(MIMEText(html_body, "html", "utf-8"))
            else:
                msg = MIMEText(body, "plain", "utf-8")

            msg["Subject"] = subject
            msg["From"] = self.mail_from or self.smtp_username
            msg["To"] = to_email

            # Подключаемся к SMTP серверу
            if self.smtp_ssl:
                # Используем SSL соединение
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, context=context, timeout=timeout)
            else:
                # Используем обычное соединение с возможным TLS
                server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=timeout)
                if self.smtp_tls:
                    server.starttls()

            # Авторизуемся
            server.login(self.smtp_username, self.smtp_password)

            # Отправляем письмо
            server.send_message(msg)

            # Закрываем соединение
            server.quit()

            return True

        except (socket.timeout, smtplib.SMTPException, Exception) as e:
            # Логируем ошибку (в продакшене лучше использовать proper logging)
            print(f"Failed to send email synchronously to {to_email}: {str(e)}")
            return False
        finally:
            # Восстанавливаем старый таймаут
            socket.setdefaulttimeout(old_timeout)
            # Закрываем соединение если оно открыто
            if server:
                try:
                    server.quit()
                except Exception:
                    pass

    def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """
        Отправляет письмо через SMTP (без таймаута)
        
        Args:
            to_email: Адрес получателя
            subject: Тема письма
            body: Текст письма (plain text)
            html_body: HTML версия письма (опционально)
            
        Returns:
            True если письмо отправлено успешно, False в противном случае
        """
        if not self.smtp_host or not self.smtp_username or not self.smtp_password:
            raise ValueError("SMTP credentials not configured")

        try:
            # Создаем сообщение
            if html_body:
                msg = MIMEMultipart("alternative")
                msg.attach(MIMEText(body, "plain", "utf-8"))
                msg.attach(MIMEText(html_body, "html", "utf-8"))
            else:
                msg = MIMEText(body, "plain", "utf-8")

            msg["Subject"] = subject
            msg["From"] = self.mail_from or self.smtp_username
            msg["To"] = to_email

            # Подключаемся к SMTP серверу
            if self.smtp_ssl:
                # Используем SSL соединение
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, context=context)
            else:
                # Используем обычное соединение с возможным TLS
                server = smtplib.SMTP(self.smtp_host, self.smtp_port)
                if self.smtp_tls:
                    server.starttls()

            # Авторизуемся
            server.login(self.smtp_username, self.smtp_password)

            # Отправляем письмо
            server.send_message(msg)

            # Закрываем соединение
            server.quit()

            return True

        except Exception as e:
            # Логируем ошибку (в продакшене лучше использовать proper logging)
            print(f"Failed to send email to {to_email}: {str(e)}")
            return False

