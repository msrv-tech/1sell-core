from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from src.core.repositories.coupons import CouponsRepository


class CouponValidationError(Exception):
    """Базовая ошибка валидации купона"""
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class CouponNotFoundError(CouponValidationError):
    """Купон не найден"""
    def __init__(self, code: str):
        super().__init__("COUPON_NOT_FOUND", f"Coupon '{code}' not found")


class CouponInactiveError(CouponValidationError):
    """Купон неактивен"""
    def __init__(self):
        super().__init__("COUPON_INACTIVE", "Coupon is inactive")


class CouponExpiredError(CouponValidationError):
    """Купон истёк"""
    def __init__(self):
        super().__init__("COUPON_EXPIRED", "Coupon has expired")


class CouponNotYetValidError(CouponValidationError):
    """Купон ещё не начал действовать"""
    def __init__(self):
        super().__init__("COUPON_NOT_YET_VALID", "Coupon is not yet valid")


class CouponUsageLimitReachedError(CouponValidationError):
    """Достигнут лимит использований купона"""
    def __init__(self):
        super().__init__("COUPON_USAGE_LIMIT_REACHED", "Coupon usage limit has been reached")


class CouponMinOrderAmountError(CouponValidationError):
    """Минимальная сумма заказа не достигнута"""
    def __init__(self, min_amount: Decimal):
        super().__init__(
            "COUPON_MIN_ORDER_AMOUNT",
            f"Order amount must be at least {min_amount}"
        )


class CouponService:
    """Сервис для работы с купонами и валидации"""

    def __init__(self, repository: CouponsRepository):
        self.repository = repository

    def validate_and_get_coupon(
        self,
        code: str,
        order_amount: Decimal,
        now: Optional[datetime] = None
    ) -> dict:
        """
        Валидировать купон и вернуть его данные.
        
        Args:
            code: Код купона
            order_amount: Сумма заказа
            now: Текущее время (для тестирования)
            
        Returns:
            Словарь с данными купона
            
        Raises:
            CouponValidationError: При любой ошибке валидации
        """
        if now is None:
            now = datetime.utcnow()

        # 1. Проверяем существование купона
        coupon = self.repository.get_by_code(code)
        if not coupon:
            raise CouponNotFoundError(code)

        # 2. Проверяем активность
        if not coupon["active"]:
            raise CouponInactiveError()

        # 3. Проверяем срок действия (valid_from)
        if coupon["valid_from"] is not None:
            # Убираем timezone для сравнения
            valid_from = coupon["valid_from"]
            if valid_from.tzinfo is not None:
                valid_from = valid_from.replace(tzinfo=None)
            if now < valid_from:
                raise CouponNotYetValidError()

        # 4. Проверяем срок действия (valid_until)
        if coupon["valid_until"] is not None:
            # Убираем timezone для сравнения
            valid_until = coupon["valid_until"]
            if valid_until.tzinfo is not None:
                valid_until = valid_until.replace(tzinfo=None)
            if now > valid_until:
                raise CouponExpiredError()

        # 5. Проверяем лимит использований
        if coupon["max_uses"] is not None:
            if coupon["current_uses"] >= coupon["max_uses"]:
                raise CouponUsageLimitReachedError()

        # 6. Проверяем минимальную сумму заказа
        if coupon["min_order_amount"] is not None:
            min_amount = Decimal(str(coupon["min_order_amount"]))
            if order_amount < min_amount:
                raise CouponMinOrderAmountError(min_amount)

        return coupon

    def calculate_discount(
        self,
        coupon: dict,
        order_amount: Decimal
    ) -> Decimal:
        """
        Рассчитать скидку на основе купона и суммы заказа.
        
        Args:
            coupon: Данные купона
            order_amount: Сумма заказа
            
        Returns:
            Сумма скидки
        """
        discount_type = coupon["discount_type"]
        discount_value = Decimal(str(coupon["discount_value"]))

        if discount_type == "percent":
            # Процентная скидка
            discount = (order_amount * discount_value) / Decimal("100")
        elif discount_type == "fixed":
            # Фиксированная скидка
            discount = discount_value
        else:
            raise ValueError(f"Unknown discount type: {discount_type}")

        # Скидка не может быть больше суммы заказа
        if discount > order_amount:
            discount = order_amount

        return discount.quantize(Decimal("0.01"))

    def apply_coupon(
        self,
        code: str,
        order_amount: Decimal,
        now: Optional[datetime] = None
    ) -> tuple[dict, Decimal]:
        """
        Применить купон к заказу.
        
        Args:
            code: Код купона
            order_amount: Сумма заказа
            now: Текущее время (для тестирования)
            
        Returns:
            Кортеж (coupon_data, discount_amount)
            
        Raises:
            CouponValidationError: При любой ошибке валидации
        """
        coupon = self.validate_and_get_coupon(code, order_amount, now)
        discount = self.calculate_discount(coupon, order_amount)
        return coupon, discount

    def mark_coupon_used(self, coupon_id: str) -> None:
        """
        Отметить купон как использованный (увеличить счётчик).
        
        Args:
            coupon_id: ID купона
        """
        self.repository.increment_usage(coupon_id)

