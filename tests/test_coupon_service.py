"""Unit-тесты для CouponService"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

from src.core.services.coupons import (
    CouponService,
    CouponNotFoundError,
    CouponInactiveError,
    CouponExpiredError,
    CouponNotYetValidError,
    CouponUsageLimitReachedError,
    CouponMinOrderAmountError,
)


@pytest.fixture
def mock_repository():
    """Mock репозитория купонов"""
    return MagicMock()


@pytest.fixture
def coupon_service(mock_repository):
    """Экземпляр CouponService с mock репозиторием"""
    return CouponService(mock_repository)


@pytest.fixture
def base_coupon():
    """Базовый купон для тестов"""
    return {
        "id": "coupon-123",
        "code": "TEST10",
        "discount_type": "percent",
        "discount_value": Decimal("10.00"),
        "valid_from": None,
        "valid_until": None,
        "max_uses": None,
        "current_uses": 0,
        "min_order_amount": None,
        "active": True,
    }


def test_validate_coupon_success(coupon_service, mock_repository, base_coupon):
    """Успешная валидация купона"""
    mock_repository.get_by_code.return_value = base_coupon
    
    result = coupon_service.validate_and_get_coupon(
        "TEST10",
        Decimal("100.00")
    )
    
    assert result == base_coupon
    mock_repository.get_by_code.assert_called_once_with("TEST10")


def test_validate_coupon_not_found(coupon_service, mock_repository):
    """Купон не найден"""
    mock_repository.get_by_code.return_value = None
    
    with pytest.raises(CouponNotFoundError) as exc_info:
        coupon_service.validate_and_get_coupon("NOTFOUND", Decimal("100.00"))
    
    assert exc_info.value.code == "COUPON_NOT_FOUND"


def test_validate_coupon_inactive(coupon_service, mock_repository, base_coupon):
    """Купон неактивен"""
    base_coupon["active"] = False
    mock_repository.get_by_code.return_value = base_coupon
    
    with pytest.raises(CouponInactiveError) as exc_info:
        coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"))
    
    assert exc_info.value.code == "COUPON_INACTIVE"


def test_validate_coupon_expired(coupon_service, mock_repository, base_coupon):
    """Купон истёк"""
    now = datetime(2025, 10, 15, 12, 0, 0)
    base_coupon["valid_until"] = datetime(2025, 10, 14, 23, 59, 59)
    mock_repository.get_by_code.return_value = base_coupon
    
    with pytest.raises(CouponExpiredError) as exc_info:
        coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"), now)
    
    assert exc_info.value.code == "COUPON_EXPIRED"


def test_validate_coupon_not_yet_valid(coupon_service, mock_repository, base_coupon):
    """Купон ещё не начал действовать"""
    now = datetime(2025, 10, 15, 12, 0, 0)
    base_coupon["valid_from"] = datetime(2025, 10, 16, 0, 0, 0)
    mock_repository.get_by_code.return_value = base_coupon
    
    with pytest.raises(CouponNotYetValidError) as exc_info:
        coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"), now)
    
    assert exc_info.value.code == "COUPON_NOT_YET_VALID"


def test_validate_coupon_usage_limit_reached(coupon_service, mock_repository, base_coupon):
    """Достигнут лимит использований"""
    base_coupon["max_uses"] = 10
    base_coupon["current_uses"] = 10
    mock_repository.get_by_code.return_value = base_coupon
    
    with pytest.raises(CouponUsageLimitReachedError) as exc_info:
        coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"))
    
    assert exc_info.value.code == "COUPON_USAGE_LIMIT_REACHED"


def test_validate_coupon_usage_limit_not_reached(coupon_service, mock_repository, base_coupon):
    """Лимит использований не достигнут"""
    base_coupon["max_uses"] = 10
    base_coupon["current_uses"] = 9
    mock_repository.get_by_code.return_value = base_coupon
    
    result = coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"))
    
    assert result == base_coupon


def test_validate_coupon_min_order_amount_not_reached(coupon_service, mock_repository, base_coupon):
    """Минимальная сумма заказа не достигнута"""
    base_coupon["min_order_amount"] = Decimal("500.00")
    mock_repository.get_by_code.return_value = base_coupon
    
    with pytest.raises(CouponMinOrderAmountError) as exc_info:
        coupon_service.validate_and_get_coupon("TEST10", Decimal("400.00"))
    
    assert exc_info.value.code == "COUPON_MIN_ORDER_AMOUNT"
    assert "500" in str(exc_info.value.message)


def test_validate_coupon_min_order_amount_reached(coupon_service, mock_repository, base_coupon):
    """Минимальная сумма заказа достигнута"""
    base_coupon["min_order_amount"] = Decimal("500.00")
    mock_repository.get_by_code.return_value = base_coupon
    
    result = coupon_service.validate_and_get_coupon("TEST10", Decimal("500.00"))
    
    assert result == base_coupon


def test_validate_coupon_valid_date_range(coupon_service, mock_repository, base_coupon):
    """Купон валиден в заданном диапазоне дат"""
    now = datetime(2025, 10, 15, 12, 0, 0)
    base_coupon["valid_from"] = datetime(2025, 10, 10, 0, 0, 0)
    base_coupon["valid_until"] = datetime(2025, 10, 20, 23, 59, 59)
    mock_repository.get_by_code.return_value = base_coupon
    
    result = coupon_service.validate_and_get_coupon("TEST10", Decimal("100.00"), now)
    
    assert result == base_coupon


def test_calculate_discount_percent(coupon_service, base_coupon):
    """Расчёт процентной скидки"""
    base_coupon["discount_type"] = "percent"
    base_coupon["discount_value"] = Decimal("10.00")
    
    discount = coupon_service.calculate_discount(base_coupon, Decimal("100.00"))
    
    assert discount == Decimal("10.00")


def test_calculate_discount_percent_with_rounding(coupon_service, base_coupon):
    """Расчёт процентной скидки с округлением"""
    base_coupon["discount_type"] = "percent"
    base_coupon["discount_value"] = Decimal("15.00")
    
    discount = coupon_service.calculate_discount(base_coupon, Decimal("99.99"))
    
    assert discount == Decimal("15.00")  # 99.99 * 0.15 = 14.9985 ≈ 15.00


def test_calculate_discount_fixed(coupon_service, base_coupon):
    """Расчёт фиксированной скидки"""
    base_coupon["discount_type"] = "fixed"
    base_coupon["discount_value"] = Decimal("50.00")
    
    discount = coupon_service.calculate_discount(base_coupon, Decimal("100.00"))
    
    assert discount == Decimal("50.00")


def test_calculate_discount_fixed_exceeds_order_amount(coupon_service, base_coupon):
    """Фиксированная скидка больше суммы заказа"""
    base_coupon["discount_type"] = "fixed"
    base_coupon["discount_value"] = Decimal("150.00")
    
    discount = coupon_service.calculate_discount(base_coupon, Decimal("100.00"))
    
    # Скидка не может быть больше суммы заказа
    assert discount == Decimal("100.00")


def test_calculate_discount_percent_exceeds_order_amount(coupon_service, base_coupon):
    """Процентная скидка 100%"""
    base_coupon["discount_type"] = "percent"
    base_coupon["discount_value"] = Decimal("100.00")
    
    discount = coupon_service.calculate_discount(base_coupon, Decimal("100.00"))
    
    assert discount == Decimal("100.00")


def test_apply_coupon_success(coupon_service, mock_repository, base_coupon):
    """Успешное применение купона"""
    mock_repository.get_by_code.return_value = base_coupon
    
    coupon, discount = coupon_service.apply_coupon("TEST10", Decimal("100.00"))
    
    assert coupon == base_coupon
    assert discount == Decimal("10.00")


def test_apply_coupon_with_all_validations(coupon_service, mock_repository, base_coupon):
    """Применение купона со всеми валидациями"""
    now = datetime(2025, 10, 15, 12, 0, 0)
    base_coupon["valid_from"] = datetime(2025, 10, 10, 0, 0, 0)
    base_coupon["valid_until"] = datetime(2025, 10, 20, 23, 59, 59)
    base_coupon["max_uses"] = 100
    base_coupon["current_uses"] = 50
    base_coupon["min_order_amount"] = Decimal("50.00")
    base_coupon["discount_type"] = "percent"
    base_coupon["discount_value"] = Decimal("20.00")
    mock_repository.get_by_code.return_value = base_coupon
    
    coupon, discount = coupon_service.apply_coupon("TEST10", Decimal("100.00"), now)
    
    assert coupon == base_coupon
    assert discount == Decimal("20.00")


def test_mark_coupon_used(coupon_service, mock_repository):
    """Отметка купона как использованного"""
    coupon_service.mark_coupon_used("coupon-123")
    
    mock_repository.increment_usage.assert_called_once_with("coupon-123")


def test_calculate_discount_unknown_type(coupon_service, base_coupon):
    """Неизвестный тип скидки"""
    base_coupon["discount_type"] = "unknown"
    
    with pytest.raises(ValueError) as exc_info:
        coupon_service.calculate_discount(base_coupon, Decimal("100.00"))
    
    assert "Unknown discount type" in str(exc_info.value)

