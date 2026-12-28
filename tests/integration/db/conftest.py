"""Create a fresh database per test using only an explicitly selected test server."""

import os
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from app.infrastructure.db.session import Database

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def migrate(connection: Connection, operation: str = "upgrade") -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    if operation == "downgrade":
        command.downgrade(config, "base")
    elif operation == "check":
        command.check(config)
    else:
        command.upgrade(config, "head")


@pytest.fixture
def migration_runner() -> Callable[[Connection, str], None]:
    return migrate


@pytest.fixture
async def empty_database_url() -> AsyncIterator[str]:
    value = os.environ.get("TEST_DATABASE_ADMIN_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_ADMIN_URL to the dedicated test PostgreSQL server")
    url = make_url(value)
    if (
        url.drivername != "postgresql+asyncpg"
        or url.host not in {"127.0.0.1", "localhost", "::1"}
        or url.database != "interview_hub_test"
        or url.query
    ):
        pytest.fail("Test admin URL must select loopback PostgreSQL database interview_hub_test")
    # These names contain only a fixed prefix and UUID hex, never user input.
    name = f"interview_hub_test_{uuid4().hex}"
    admin = create_async_engine(value, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    created = False
    try:
        async with admin.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
            created = True
        yield url.set(database=name).render_as_string(hide_password=False)
    finally:
        if created:
            async with admin.connect() as connection:
                await connection.execute(text(f'DROP DATABASE "{name}"'))
        await admin.dispose()


@pytest.fixture
async def database(empty_database_url: str) -> AsyncIterator[Database]:
    database = Database(empty_database_url)
    try:
        async with database.engine.begin() as connection:
            await connection.run_sync(migrate)
        yield database
    finally:
        await database.dispose()
