"""Explicit local target selection; programmatic connections support isolated tests."""

import asyncio

from alembic.util import CommandError
from sqlalchemy.engine import Connection, make_url

from alembic import context
from app.core.config import Settings
from app.infrastructure.db.models import Base
from app.infrastructure.db.session import create_database_engine

config = context.config


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def selected_url() -> str:
    selected = context.get_x_argument(as_dictionary=True).get("database")
    if not selected:
        raise CommandError("Select the local target explicitly with -x database=<database_name>")
    url = Settings().database_url.get_secret_value()
    parsed = make_url(url)
    if (
        parsed.host not in {"localhost", "127.0.0.1", "::1"}
        or parsed.database != selected
        or parsed.query
    ):
        raise CommandError(
            "Selected database must match DATABASE_URL "
            "and use a loopback host without query options"
        )
    return url


async def migrate_online(url: str) -> None:
    engine = create_database_engine(url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=selected_url(),
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
elif (connection := config.attributes.get("connection")) is not None:
    migrate(connection)
else:
    asyncio.run(migrate_online(selected_url()))
