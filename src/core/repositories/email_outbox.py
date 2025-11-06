from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class EmailOutboxRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._table = Table("email_outbox", md, autoload_with=session.bind)

    def enqueue(self, to_email: str, subject: str, body: str, locale: str, template: str, payload: dict | None = None, priority: int = 10) -> int:
        """
        Добавляет письмо в очередь отправки
        
        Args:
            to_email: Адрес получателя
            subject: Тема письма
            body: Текст письма
            locale: Локаль
            template: Имя шаблона
            payload: Дополнительные данные (JSON)
            priority: Приоритет письма (1 = высокий, 10 = обычный)
        """
        res = self.session.execute(
            self._table.insert().values(
                to_email=to_email,
                subject=subject,
                body=body,
                locale=locale,
                template=template,
                payload=payload or {},
                priority=priority,
            )
        )
        return int(res.inserted_primary_key[0])

    def get_pending(self, limit: int = 100, priority: int | None = None) -> list[dict]:
        """
        Получает список неотправленных писем из очереди
        
        Args:
            limit: Максимальное количество писем для обработки за раз
            priority: Если указан, возвращает только письма с этим приоритетом
            
        Returns:
            Список словарей с данными писем, отсортированный по приоритету (1 сначала) и дате создания
        """
        query = (
            select(self._table)
            .where(self._table.c.sent_at.is_(None))
            .order_by(self._table.c.priority.asc(), self._table.c.created_at.asc())
            .limit(limit)
        )
        
        if priority is not None:
            query = query.where(self._table.c.priority == priority)
        
        rows = (
            self.session.execute(query)
            .mappings()
            .all()
        )
        return [dict(row) for row in rows]

    def mark_as_sent(self, email_id: int) -> bool:
        """
        Помечает письмо как отправленное
        
        Args:
            email_id: ID письма в таблице email_outbox
            
        Returns:
            True если обновление выполнено успешно
        """
        result = self.session.execute(
            update(self._table)
            .where(self._table.c.id == email_id)
            .values(sent_at=datetime.now(timezone.utc))
        )
        return result.rowcount > 0


