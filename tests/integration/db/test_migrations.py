"""Fresh Alembic migrations, seed preservation, schema drift and explicit CLI selection."""

import asyncio
import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, make_url

from app.domain.study.entities import LOCAL_PROFILE_ID
from app.infrastructure.db.models import Base
from app.infrastructure.db.session import Database

pytestmark = [pytest.mark.anyio, pytest.mark.postgres]
ROOT = Path(__file__).resolve().parents[3]


async def test_fresh_upgrade_repeat_seed_drift_and_downgrade(
    empty_database_url: str, migration_runner: Callable[[Connection, str], None]
) -> None:
    database = Database(empty_database_url)
    try:
        async with database.engine.begin() as connection:
            assert await connection.run_sync(lambda conn: inspect(conn).get_table_names()) == []
            await connection.run_sync(migration_runner, "upgrade")
        async with database.transaction() as uow:
            profile = await uow.profiles.get_local()
            assert profile is not None and profile.id == LOCAL_PROFILE_ID
        async with database.engine.begin() as connection:
            await connection.execute(text("UPDATE study_profiles SET timezone = 'Europe/Kyiv'"))
            await connection.run_sync(migration_runner, "upgrade")
            await connection.run_sync(migration_runner, "check")
            assert await connection.scalar(text("SELECT count(*) FROM study_profiles")) == 1
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "0001_learning_state"
            )
            tables = await connection.run_sync(lambda conn: inspect(conn).get_table_names())
            assert set(tables) == {*Base.metadata.tables, "alembic_version"}
            for table in Base.metadata.sorted_tables:
                foreign_keys = await connection.run_sync(
                    lambda conn, name=table.name: inspect(conn).get_foreign_keys(name)
                )
                assert all(fk["referred_table"] == "study_profiles" for fk in foreign_keys)
                checks = await connection.run_sync(
                    lambda conn, name=table.name: inspect(conn).get_check_constraints(name)
                )
                assert {c["name"] for c in checks} == {
                    c.name for c in table.constraints if c.__class__.__name__ == "CheckConstraint"
                }
                columns = await connection.run_sync(
                    lambda conn, name=table.name: inspect(conn).get_columns(name)
                )
                assert all(
                    column["type"].timezone for column in columns if column["name"].endswith("_at")
                )
            state_indexes = await connection.run_sync(
                lambda conn: inspect(conn).get_indexes("review_states")
            )
            assert state_indexes[0]["column_names"] == ["profile_id", "due_at"]
            event_indexes = await connection.run_sync(
                lambda conn: inspect(conn).get_indexes("review_events")
            )
            reviewed_index = next(
                i for i in event_indexes if i["name"] == "ix_review_events_profile_reviewed"
            )
            assert reviewed_index["column_names"] == ["profile_id", "reviewed_at"]
            assert reviewed_index["column_sorting"] == {"reviewed_at": ("desc",)}
        async with database.transaction() as uow:
            preserved = await uow.profiles.get_local()
            assert preserved is not None
            assert preserved.created_at == profile.created_at
            assert preserved.timezone == "Europe/Kyiv"
        # Only the UUID-named database created by this fixture is downgraded.
        async with database.engine.begin() as connection:
            await connection.run_sync(migration_runner, "downgrade")
            assert await connection.run_sync(lambda conn: inspect(conn).get_table_names()) == [
                "alembic_version"
            ]
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_proc "
                        "WHERE proname = 'reject_review_event_mutation'"
                    )
                )
                == 0
            )
            await connection.run_sync(migration_runner, "upgrade")
            await connection.run_sync(migration_runner, "check")
    finally:
        await database.dispose()


async def test_cli_upgrade_selected_database_twice(empty_database_url: str) -> None:
    name = make_url(empty_database_url).database
    env = {**os.environ, "DATABASE_URL": empty_database_url}
    for _ in range(2):
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(ROOT / "alembic.ini"),
            "-x",
            f"database={name}",
            "upgrade",
            "head",
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        assert process.returncode == 0, (stdout + stderr).decode()
    database = Database(empty_database_url)
    try:
        async with database.transaction() as uow:
            assert await uow.profiles.get_local() is not None
    finally:
        await database.dispose()
