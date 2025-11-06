"""Email sending tasks for Celery"""
from __future__ import annotations

import os
from ..celery_app import celery_app
from ..db import session_scope
from ..repositories.email_outbox import EmailOutboxRepository
from ..services.email_sender import EmailSender


@celery_app.task(name="src.core.tasks.email.send_high_priority_emails")
def send_high_priority_emails() -> dict:
    """
    Обрабатывает очередь email_outbox и отправляет высокоприоритетные письма (OTP коды) через SMTP.
    Запускается чаще (каждую минуту) для быстрой доставки критичных писем.
    """
    limit = int(os.getenv("EMAIL_HIGH_PRIORITY_BATCH_SIZE", "20"))
    
    try:
        email_sender = EmailSender()
        sent_count = 0
        failed_count = 0
        errors = []
        
        # Проверяем наличие настроек SMTP
        if not email_sender.smtp_host or not email_sender.smtp_username:
            return {
                "status": "error",
                "error": "SMTP credentials not configured",
                "sent": 0,
                "failed": 0,
            }
        
        with session_scope() as s:
            email_outbox = EmailOutboxRepository(s)
            # Получаем только высокоприоритетные письма (priority=1)
            pending_emails = email_outbox.get_pending(limit=limit, priority=1)
            
            for email_data in pending_emails:
                email_id = email_data["id"]
                to_email = email_data["to_email"]
                subject = email_data["subject"]
                body = email_data["body"]
                
                try:
                    # Отправляем письмо через SMTP
                    success = email_sender.send_email(
                        to_email=to_email,
                        subject=subject,
                        body=body,
                    )
                    
                    if success:
                        # Помечаем как отправленное
                        email_outbox.mark_as_sent(email_id)
                        sent_count += 1
                    else:
                        failed_count += 1
                        errors.append(f"Failed to send email {email_id} to {to_email}")
                        
                except Exception as e:
                    failed_count += 1
                    error_msg = f"Error sending email {email_id} to {to_email}: {str(e)}"
                    errors.append(error_msg)
                    # Не помечаем как отправленное при ошибке
                    # Письмо останется в очереди для повторной попытки
                
                # Коммитим транзакцию после каждого письма для надежности
                s.commit()
            
            return {
                "status": "success",
                "processed": len(pending_emails),
                "sent": sent_count,
                "failed": failed_count,
                "errors": errors[:10],  # Ограничиваем количество ошибок в ответе
            }
            
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "sent": 0,
            "failed": 0,
        }


@celery_app.task(name="src.core.tasks.email.send_pending_emails")
def send_pending_emails() -> dict:
    """
    Обрабатывает очередь email_outbox и отправляет неотправленные письма через SMTP.
    Обрабатывает письма с обычным приоритетом (priority >= 10).
    Высокоприоритетные письма (priority=1) обрабатываются отдельной задачей send_high_priority_emails.
    """
    limit = int(os.getenv("EMAIL_BATCH_SIZE", "50"))
    
    try:
        email_sender = EmailSender()
        sent_count = 0
        failed_count = 0
        errors = []
        
        # Проверяем наличие настроек SMTP
        if not email_sender.smtp_host or not email_sender.smtp_username:
            return {
                "status": "error",
                "error": "SMTP credentials not configured",
                "sent": 0,
                "failed": 0,
            }
        
        with session_scope() as s:
            email_outbox = EmailOutboxRepository(s)
            # Получаем все неотправленные письма (сортировка по приоритету автоматически ставит высокоприоритетные первыми)
            # Но мы обрабатываем их все, так как высокоприоритетные уже обработаны отдельной задачей
            pending_emails = email_outbox.get_pending(limit=limit)
            
            for email_data in pending_emails:
                email_id = email_data["id"]
                to_email = email_data["to_email"]
                subject = email_data["subject"]
                body = email_data["body"]
                
                try:
                    # Отправляем письмо через SMTP
                    success = email_sender.send_email(
                        to_email=to_email,
                        subject=subject,
                        body=body,
                    )
                    
                    if success:
                        # Помечаем как отправленное
                        email_outbox.mark_as_sent(email_id)
                        sent_count += 1
                    else:
                        failed_count += 1
                        errors.append(f"Failed to send email {email_id} to {to_email}")
                        
                except Exception as e:
                    failed_count += 1
                    error_msg = f"Error sending email {email_id} to {to_email}: {str(e)}"
                    errors.append(error_msg)
                    # Не помечаем как отправленное при ошибке
                    # Письмо останется в очереди для повторной попытки
                
                # Коммитим транзакцию после каждого письма для надежности
                s.commit()
            
            return {
                "status": "success",
                "processed": len(pending_emails),
                "sent": sent_count,
                "failed": failed_count,
                "errors": errors[:10],  # Ограничиваем количество ошибок в ответе
            }
            
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "sent": 0,
            "failed": 0,
        }

