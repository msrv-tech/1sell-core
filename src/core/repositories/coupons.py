from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session


class CouponsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        md = MetaData()
        self._coupons = Table("coupons", md, autoload_with=session.bind)

    def get_by_code(self, code: str) -> dict | None:
        """Получить купон по коду в рамках текущего тенанта (через RLS)"""
        row = self.session.execute(
            select(self._coupons).where(self._coupons.c.code == code)
        ).mappings().first()
        return dict(row) if row else None

    def get_by_id(self, coupon_id: str) -> dict | None:
        """Получить купон по ID"""
        row = self.session.execute(
            select(self._coupons).where(self._coupons.c.id == coupon_id)
        ).mappings().first()
        return dict(row) if row else None

    def increment_usage(self, coupon_id: str) -> None:
        """Увеличить счётчик использований купона"""
        self.session.execute(
            update(self._coupons)
            .where(self._coupons.c.id == coupon_id)
            .values(
                current_uses=self._coupons.c.current_uses + 1,
                updated_at=datetime.utcnow()
            )
        )

    def create(
        self,
        code: str,
        discount_type: str,
        discount_value: float,
        valid_from: Optional[datetime] = None,
        valid_until: Optional[datetime] = None,
        max_uses: Optional[int] = None,
        min_order_amount: Optional[float] = None,
        active: bool = True,
    ) -> str:
        """Создать новый купон"""
        import uuid
        coupon_id = str(uuid.uuid4())
        
        self.session.execute(
            self._coupons.insert().values(
                id=coupon_id,
                code=code,
                discount_type=discount_type,
                discount_value=discount_value,
                valid_from=valid_from,
                valid_until=valid_until,
                max_uses=max_uses,
                min_order_amount=min_order_amount,
                active=active,
            )
        )
        return coupon_id

    def update(
        self,
        coupon_id: str,
        **fields
    ) -> None:
        """Обновить поля купона"""
        if fields:
            fields["updated_at"] = datetime.utcnow()
            self.session.execute(
                update(self._coupons)
                .where(self._coupons.c.id == coupon_id)
                .values(**fields)
            )

    def deactivate(self, coupon_id: str) -> None:
        """Деактивировать купон"""
        self.update(coupon_id, active=False)

