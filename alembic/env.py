from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL
from alembic import context


config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logging", True):
    fileConfig(config.config_file_name)

target_metadata = None


def get_url() -> URL:
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_MIGRATION_USER") or os.getenv("DB_USER", "onesell"),
        password=os.getenv("DB_MIGRATION_PASSWORD") or os.getenv("DB_PASSWORD", "onesell"),
        host=os.getenv("DB_HOST", "pg"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "onesell"),
    )


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(get_url(), poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()


