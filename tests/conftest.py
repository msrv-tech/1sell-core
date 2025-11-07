"""
Pytest configuration and fixtures
"""
import os
import sys
import pytest

os.environ.setdefault("ACCESS_TTL_SECONDS", "900")
os.environ.setdefault("REFRESH_TTL_SECONDS", "2592000")
os.environ.setdefault("ENV", "test")
os.environ.setdefault("AUTH_MODE", "otp+password")

# Глушим SMTP настройки в тестовой среде
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_PORT"] = "465"
os.environ["SMTP_USERNAME"] = ""
os.environ["SMTP_PASSWORD"] = ""
os.environ.setdefault("MAIL_FROM", "")


pytest_plugins = ("pytest_asyncio",)


@pytest.fixture(autouse=True)
def reset_auth_ttl(monkeypatch):
    """Сбрасывает TTL токенов на дефолтные значения перед каждым тестом"""
    monkeypatch.setenv("ACCESS_TTL_SECONDS", "900")
    monkeypatch.setenv("REFRESH_TTL_SECONDS", "2592000")


# Global flag to ensure seed runs only once
_seed_executed = False


@pytest.fixture(autouse=True)
def clean_database():
    """
    Fixture to clean database between tests
    """
    yield
    
    # Clean up after test
    try:
        from src.core.db import session_scope
        from sqlalchemy import MetaData, Table, delete
        
        with session_scope() as s:
            md = MetaData()
            
            # Clean cart-related tables
            tables_to_clean = [
                'cart_items',
                'carts',
                'idempotency_keys',
                'user_addresses',
                'email_outbox',
                'email_otps',
                'access_tokens',
                'refresh_tokens',
                'password_resets',
            ]
            for table_name in tables_to_clean:
                try:
                    table = Table(table_name, md, autoload_with=s.bind)
                    s.execute(delete(table))
                except Exception:
                    pass  # Table might not exist
            
            s.commit()
    except Exception:
        pass  # Don't fail tests if cleanup fails


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """
    Fixture to setup test database before running tests.
    This runs once per test session.
    """
    global _seed_executed
    
    # Only run if RUN_DB_TESTS is set
    if os.getenv("RUN_DB_TESTS") != "1":
        return
    
    # Only seed once per test session
    if _seed_executed:
        print("\n♻️  Database already seeded, skipping...\n")
        yield
        return
    
    _seed_executed = True
    
    # Seed the database with test data
    # Import and run the seeder directly to ensure it runs in test context
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
    
    try:
        from scripts.seed_clothing_store import main as seed_main
        print("\n🌱 Seeding test database...")
        result = seed_main()
        if result != 0:
            print("⚠️  Warning: Seed script returned non-zero exit code")
        print("✅ Test database seeded\n")
    except Exception as e:
        print(f"❌ Error seeding test database: {e}")
        # Don't fail - data might already exist from CI seed step
    
    yield
    
    # Cleanup after tests (optional)
    # We don't clean up because other tests might need the data

