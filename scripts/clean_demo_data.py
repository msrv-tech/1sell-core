#!/usr/bin/env python3
"""
Скрипт для очистки всех демо данных о товарах

Удаляет все продукты, оферы, цены и связанные данные из базы данных.
"""

import logging
import sys
import os
from datetime import datetime, timezone

# Добавляем путь к проекту
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import MetaData, Table, delete, text

from src.core.db import session_scope

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DemoDataCleaner:
    """Класс для очистки демо данных"""
    
    def __init__(self):
        self.stats = {
            "products_deleted": 0,
            "offers_deleted": 0,
            "prices_deleted": 0,
            "stocks_deleted": 0,
            "cart_items_deleted": 0,
            "order_items_deleted": 0,
            "errors": 0
        }
    
    def clean_all_demo_data(self):
        """Удаляет все демо данные"""
        logger.info("Начинаем очистку всех демо данных...")
        
        with session_scope() as s:
            md = MetaData()
            
            try:
                # Получаем все таблицы
                t_products = Table("products", md, autoload_with=s.bind)
                t_offers = Table("offers", md, autoload_with=s.bind)
                t_prices = Table("prices", md, autoload_with=s.bind)
                t_stocks = Table("stocks", md, autoload_with=s.bind)
                t_cart_items = Table("cart_items", md, autoload_with=s.bind)
                t_order_items = Table("order_items", md, autoload_with=s.bind)
                
                # Удаляем в правильном порядке (сначала зависимые таблицы)
                
                # 1. Удаляем элементы корзин
                logger.info("Удаляем элементы корзин...")
                result = s.execute(delete(t_cart_items))
                self.stats["cart_items_deleted"] = result.rowcount
                logger.info(f"Удалено элементов корзин: {result.rowcount}")
                
                # 2. Удаляем элементы заказов
                logger.info("Удаляем элементы заказов...")
                result = s.execute(delete(t_order_items))
                self.stats["order_items_deleted"] = result.rowcount
                logger.info(f"Удалено элементов заказов: {result.rowcount}")
                
                # 3. Удаляем цены
                logger.info("Удаляем цены...")
                result = s.execute(delete(t_prices))
                self.stats["prices_deleted"] = result.rowcount
                logger.info(f"Удалено цен: {result.rowcount}")
                
                # 4. Удаляем остатки
                logger.info("Удаляем остатки...")
                result = s.execute(delete(t_stocks))
                self.stats["stocks_deleted"] = result.rowcount
                logger.info(f"Удалено остатков: {result.rowcount}")
                
                # 5. Удаляем оферы
                logger.info("Удаляем оферы...")
                result = s.execute(delete(t_offers))
                self.stats["offers_deleted"] = result.rowcount
                logger.info(f"Удалено оферов: {result.rowcount}")
                
                # 6. Удаляем продукты
                logger.info("Удаляем продукты...")
                result = s.execute(delete(t_products))
                self.stats["products_deleted"] = result.rowcount
                logger.info(f"Удалено продуктов: {result.rowcount}")
                
                # Коммитим все изменения
                s.commit()
                logger.info("Все демо данные успешно удалены!")
                
            except Exception as e:
                logger.error(f"Ошибка при удалении данных: {e}")
                s.rollback()
                self.stats["errors"] += 1
                raise
    
    def print_stats(self):
        """Выводит статистику очистки"""
        logger.info("=== СТАТИСТИКА ОЧИСТКИ ДЕМО ДАННЫХ ===")
        logger.info(f"Продуктов удалено: {self.stats['products_deleted']}")
        logger.info(f"Оферов удалено: {self.stats['offers_deleted']}")
        logger.info(f"Цен удалено: {self.stats['prices_deleted']}")
        logger.info(f"Остатков удалено: {self.stats['stocks_deleted']}")
        logger.info(f"Элементов корзин удалено: {self.stats['cart_items_deleted']}")
        logger.info(f"Элементов заказов удалено: {self.stats['order_items_deleted']}")
        logger.info(f"Ошибок: {self.stats['errors']}")
        logger.info("=====================================")


def main():
    """Основная функция"""
    try:
        logger.info("🧹 Очистка всех демо данных о товарах")
        logger.info("⚠️  ВНИМАНИЕ: Это удалит ВСЕ продукты, оферы, цены и связанные данные!")
        
        # Подтверждение
        confirm = input("Вы уверены? Введите 'yes' для подтверждения: ")
        if confirm.lower() != 'yes':
            logger.info("Операция отменена")
            return 0
        
        cleaner = DemoDataCleaner()
        cleaner.clean_all_demo_data()
        cleaner.print_stats()
        
        logger.info("✅ Очистка завершена успешно!")
        logger.info("Теперь база данных готова для новых данных.")
        return 0
        
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
