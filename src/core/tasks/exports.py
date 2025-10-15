"""Export tasks for Celery"""
from __future__ import annotations

from typing import Dict, Any

from ..celery_app import celery_app
from ..services.orders_export_job import handle_orders_export


@celery_app.task(name="src.core.tasks.exports.export_orders")
def export_orders(payload: Dict[str, Any]) -> dict:
    """
    Задача экспорта заказов в фоне.
    
    Args:
        payload: Словарь с параметрами экспорта:
            - export_id: ID записи в таблице exports
            - params: параметры фильтрации (updated_since, limit, format)
    
    Returns:
        Словарь со статусом выполнения
    """
    try:
        handle_orders_export(payload)
        return {
            "status": "success",
            "export_id": payload.get("export_id"),
        }
    except Exception as e:
        return {
            "status": "error",
            "export_id": payload.get("export_id"),
            "error": str(e),
        }

