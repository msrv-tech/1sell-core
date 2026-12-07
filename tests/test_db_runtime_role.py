import asyncio
import os
import traceback
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from src.core import db
from src.core.app import create_app
from src.core.services import ttl_cleanup


@pytest.fixture(autouse=True)
def isolate_cleanup_scheduler(monkeypatch):
    async def wait_for_shutdown(stop_event):
        await stop_event.wait()

    def start_scheduler(loop):
        stop_event = asyncio.Event()
        return stop_event, loop.create_task(wait_for_shutdown(stop_event))

    monkeypatch.setattr(ttl_cleanup, "start_cleanup_scheduler", start_scheduler)


@pytest.mark.parametrize(
    ("flags", "message"),
    [
        ((False, False, False), None),
        ((True, False, False), "SUPERUSER"),
        ((False, True, False), "BYPASSRLS"),
        ((False, False, True), "table owner"),
    ],
)
@pytest.mark.asyncio
async def test_production_startup_checks_runtime_role(monkeypatch, flags, message):
    monkeypatch.setenv("ENV", "production")
    engine = MagicMock()
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.one.return_value = flags
    monkeypatch.setattr(db, "_engine", engine)

    app = create_app()
    if message:
        with pytest.raises(RuntimeError, match=message):
            async with app.router.lifespan_context(app):
                pytest.fail("Core started with a privileged role")
    else:
        async with app.router.lifespan_context(app):
            assert app.state.ttl_cleanup_stop.is_set() is False
    connection.execute.assert_called_once_with(db._RUNTIME_ROLE_CHECK)


@pytest.mark.parametrize("env", ["test", "dev"])
@pytest.mark.asyncio
async def test_non_production_skips_runtime_role_check(monkeypatch, env):
    monkeypatch.setenv("ENV", env)
    check_role = MagicMock()
    monkeypatch.setattr(db, "verify_runtime_role", check_role)

    app = create_app()
    async with app.router.lifespan_context(app):
        check_role.assert_not_called()


@pytest.mark.asyncio
async def test_production_connection_error_is_sanitized(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    engine = MagicMock()
    engine.connect.side_effect = OSError("postgresql://runtime:secret@db/core")
    monkeypatch.setattr(db, "_engine", engine)

    app = create_app()
    with pytest.raises(RuntimeError, match="could not connect to PostgreSQL") as error:
        async with app.router.lifespan_context(app):
            pytest.fail("Core started without PostgreSQL")
    assert "secret" not in "".join(traceback.format_exception(error.value))


def test_runtime_url_preserves_password(monkeypatch):
    password = "p@ss:/%?#word"
    monkeypatch.setenv("DB_PASSWORD", password)

    assert db.build_database_url().password == password


@pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="requires dedicated PostgreSQL")
def test_postgres_role_and_indirect_ownership(monkeypatch):
    suffix = uuid4().hex
    runtime = f"runtime_{suffix}"
    group = f"group_{suffix}"
    owner = f"owner_{suffix}"
    schema = f"app_{suffix}"

    # DDL and membership changes are rolled back in the dedicated test database.
    with db._engine.connect() as connection:
        with connection.begin() as transaction:
            engine = MagicMock()
            engine.connect.return_value.__enter__.return_value = connection
            monkeypatch.setattr(db, "_engine", engine)

            with pytest.raises(RuntimeError, match="SUPERUSER"):
                db.verify_runtime_role()

            connection.exec_driver_sql(f"CREATE ROLE {runtime} NOSUPERUSER NOBYPASSRLS")
            connection.exec_driver_sql(f"CREATE ROLE {group}")
            connection.exec_driver_sql(f"CREATE ROLE {owner}")
            connection.exec_driver_sql(f"CREATE SCHEMA {schema} AUTHORIZATION {owner}")
            connection.exec_driver_sql(f"CREATE TABLE {schema}.products (id integer)")
            connection.exec_driver_sql(f"ALTER TABLE {schema}.products OWNER TO {owner}")
            connection.exec_driver_sql(f"SET SESSION AUTHORIZATION {runtime}")
            db.verify_runtime_role()

            connection.exec_driver_sql("RESET SESSION AUTHORIZATION")
            connection.exec_driver_sql(f"ALTER ROLE {group} BYPASSRLS")
            connection.exec_driver_sql(f"GRANT {group} TO {runtime}")
            connection.exec_driver_sql(f"SET SESSION AUTHORIZATION {runtime}")
            with pytest.raises(RuntimeError, match="BYPASSRLS"):
                db.verify_runtime_role()

            connection.exec_driver_sql("RESET SESSION AUTHORIZATION")
            connection.exec_driver_sql(f"ALTER ROLE {group} NOBYPASSRLS")
            connection.exec_driver_sql(f"GRANT {owner} TO {group}")
            connection.exec_driver_sql(f"SET SESSION AUTHORIZATION {runtime}")
            with pytest.raises(RuntimeError, match="table owner"):
                db.verify_runtime_role()

            transaction.rollback()
