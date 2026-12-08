"""Authenticated SMTP transport for the outbox and immediate OTP delivery."""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from contextlib import suppress
from email.message import EmailMessage


logger = logging.getLogger(__name__)


class EmailSender:
    def __init__(self) -> None:
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "465"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.mail_from = os.getenv("MAIL_FROM") or self.smtp_username
        self.smtp_tls = os.getenv("SMTP_TLS", "").lower() == "true"
        self.smtp_ssl = os.getenv("SMTP_SSL", "").lower() == "true"

    def send_email_sync(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: str | None = None,
        timeout: int = 3,
    ) -> bool:
        if not (self.smtp_host and self.smtp_username and self.smtp_password):
            raise ValueError("SMTP credentials not configured")
        if self.smtp_ssl and self.smtp_tls:
            raise ValueError("Select exactly one SMTP encryption mode")
        if os.getenv("ENV") == "production" and not (self.smtp_ssl or self.smtp_tls):
            raise ValueError("SMTP encryption is required in production")

        server = None
        try:
            message = EmailMessage()
            message["Subject"] = subject
            message["From"] = self.mail_from
            message["To"] = to_email
            message.set_content(body)
            if html_body:
                message.add_alternative(html_body, subtype="html")

            if self.smtp_ssl:
                server = smtplib.SMTP_SSL(
                    self.smtp_host, self.smtp_port, context=ssl.create_default_context(), timeout=timeout,
                )
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=timeout)
                if self.smtp_tls:
                    server.starttls(context=ssl.create_default_context())

            server.login(self.smtp_username, self.smtp_password)
            server.send_message(message)
            return True
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            logger.warning("SMTP delivery failed", extra={"error_type": type(exc).__name__})
            return False
        finally:
            if server is not None:
                with suppress(OSError, smtplib.SMTPException):
                    server.quit()
                with suppress(OSError):
                    server.close()

    def send_email(self, to_email: str, subject: str, body: str, html_body: str | None = None) -> bool:
        return self.send_email_sync(to_email, subject, body, html_body, timeout=10)
