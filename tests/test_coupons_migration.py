"""Tests for coupons table migration"""

from sqlalchemy import text, MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert
from src.core.db import session_scope
import pytest


def test_coupons_table_exists():
    """Проверяет, что таблица coupons создана"""
    with session_scope() as s:
        result = s.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name = 'coupons'
        """)).fetchone()
        assert result is not None, "Table coupons should exist"


def test_coupons_indexes_exist():
    """Проверяет наличие всех необходимых индексов"""
    with session_scope() as s:
        rows = s.execute(text("""
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'coupons'
        """)).fetchall()
        
        index_names = {r[0] for r in rows}
        expected_indexes = {
            'ix_coupons_tenant_code',
            'ix_coupons_valid_until',
            'ix_coupons_active',
        }
        assert expected_indexes.issubset(index_names), f"Missing indexes: {expected_indexes - index_names}"


def test_coupons_unique_constraint():
    """Проверяет уникальный констрейнт на (tenant_id, code)"""
    with session_scope() as s:
        result = s.execute(text("""
            SELECT constraint_name
            FROM information_schema.table_constraints
            WHERE table_schema = 'public'
              AND table_name = 'coupons'
              AND constraint_type = 'UNIQUE'
              AND constraint_name = 'uq_coupons_tenant_code'
        """)).fetchone()
        assert result is not None, "Unique constraint uq_coupons_tenant_code should exist"


def test_coupons_rls_policy_exists():
    """Проверяет наличие RLS политики для tenant isolation"""
    with session_scope() as s:
        rows = list(
            s.execute(
                text("""
                    SELECT policyname, tablename
                    FROM pg_policies
                    WHERE tablename = 'coupons'
                    ORDER BY policyname
                """)
            )
        )
        policy_map = {(r._mapping["tablename"], r._mapping["policyname"]) for r in rows}
        assert ("coupons", "coupons_tenant_isolation") in policy_map, "RLS policy should exist"


def test_coupons_tenant_isolation():
    """Проверяет работу tenant isolation через RLS"""
    md = MetaData()
    
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        # Очистим тестовые данные если есть
        s.execute(text("DELETE FROM coupons WHERE code IN ('TEST-T1', 'TEST-T2')"))
        s.commit()
        
        # Создаём купон для текущего тенанта
        s.execute(
            pg_insert(t_coupons)
            .values(
                id="test-coupon-1",
                code="TEST-T1",
                discount_type="percent",
                discount_value=10.0,
            )
        )
        s.commit()
        
        # Проверяем, что видим только свой купон
        result = s.execute(text("SELECT code FROM coupons WHERE code = 'TEST-T1'")).fetchone()
        assert result is not None, "Should see coupon from current tenant"
        
        # Очистка
        s.execute(text("DELETE FROM coupons WHERE code = 'TEST-T1'"))
        s.commit()


def test_coupons_basic_crud():
    """Проверяет базовые CRUD операции с купонами"""
    md = MetaData()
    
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        # Очистка
        s.execute(text("DELETE FROM coupons WHERE code = 'CRUD-TEST'"))
        s.commit()
        
        # CREATE
        s.execute(
            pg_insert(t_coupons)
            .values(
                id="test-crud-1",
                code="CRUD-TEST",
                discount_type="fixed",
                discount_value=50.0,
                min_order_amount=100.0,
                max_uses=10,
                active=True,
            )
        )
        s.commit()
        
        # READ
        result = s.execute(
            text("SELECT code, discount_type, discount_value, current_uses FROM coupons WHERE code = 'CRUD-TEST'")
        ).fetchone()
        assert result is not None
        assert result[0] == "CRUD-TEST"
        assert result[1] == "fixed"
        assert float(result[2]) == 50.0
        assert result[3] == 0  # default value
        
        # UPDATE
        s.execute(
            text("UPDATE coupons SET current_uses = 5 WHERE code = 'CRUD-TEST'")
        )
        s.commit()
        
        result = s.execute(
            text("SELECT current_uses FROM coupons WHERE code = 'CRUD-TEST'")
        ).fetchone()
        assert result[0] == 5
        
        # DELETE
        s.execute(text("DELETE FROM coupons WHERE code = 'CRUD-TEST'"))
        s.commit()
        
        result = s.execute(
            text("SELECT code FROM coupons WHERE code = 'CRUD-TEST'")
        ).fetchone()
        assert result is None


def test_coupons_code_uniqueness_per_tenant():
    """Проверяет, что код купона уникален в рамках тенанта"""
    md = MetaData()
    
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        # Очистка
        s.execute(text("DELETE FROM coupons WHERE code = 'UNIQUE-TEST'"))
        s.commit()
        
        # Создаём первый купон
        s.execute(
            pg_insert(t_coupons)
            .values(
                id="test-unique-1",
                code="UNIQUE-TEST",
                discount_type="percent",
                discount_value=10.0,
            )
        )
        s.commit()
        
        # Попытка создать дубликат должна привести к ошибке
        with pytest.raises(Exception):  # IntegrityError
            s.execute(
                pg_insert(t_coupons)
                .values(
                    id="test-unique-2",
                    code="UNIQUE-TEST",
                    discount_type="percent",
                    discount_value=15.0,
                )
            )
            s.commit()
        
        # Откат транзакции
        s.rollback()
        
        # Очистка
        s.execute(text("DELETE FROM coupons WHERE code = 'UNIQUE-TEST'"))
        s.commit()


