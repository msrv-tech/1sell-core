from __future__ import annotations

import os
from contextlib import contextmanager
from .mw.tenant import get_tenant_id  # lazy contextvar access
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session


def build_database_url() -> str:
    user = os.getenv("DB_USER", "appuser")
    password = os.getenv("DB_PASSWORD", "apppassword")
    host = os.getenv("DB_HOST", "pg")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "appdb")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"


_engine = create_engine(build_database_url(), pool_pre_ping=True, future=True)
_SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False, future=True)


@contextmanager
def session_scope() -> Iterator[Session]:
    session: Session = _SessionLocal()
    try:
        # Устанавливаем tenant_id для RLS (может быть пустым в фоновых задачах)
        try:
            tenant_id = os.getenv("TEST_TENANT_ID") or get_tenant_id()
        except Exception:
            tenant_id = os.getenv("TEST_TENANT_ID") or "default"
        session.execute(text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": tenant_id})
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
