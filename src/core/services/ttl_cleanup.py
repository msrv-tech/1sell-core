from __future__ import annotations

import asyncio
import os
from typing import Optional

from sqlalchemy import text

from ..db import session_scope


TTL_DAYS = int(os.getenv("CART_TTL_DAYS", "30"))
INTERVAL_SECONDS = int(os.getenv("CART_CLEANUP_INTERVAL_SECONDS", "3600"))


async def _cleanup_loop(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            with session_scope() as s:
                s.execute(
                    text(
                        "DELETE FROM carts WHERE updated_at < (CURRENT_TIMESTAMP - INTERVAL :days || ' days')"
                    ),
                    {"days": TTL_DAYS},
                )
        except Exception:
            # не прерываем цикл из-за исключений
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            continue


def start_cleanup_scheduler(loop: Optional[asyncio.AbstractEventLoop] = None) -> asyncio.Event:
    """Запускает фоновую задачу очистки TTL корзин. Возвращает событие для остановки."""
    loop = loop or asyncio.get_event_loop()
    stop_event: asyncio.Event = asyncio.Event()
    loop.create_task(_cleanup_loop(stop_event))
    return stop_event


