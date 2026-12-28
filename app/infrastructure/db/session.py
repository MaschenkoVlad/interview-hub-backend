"""Lazy engine ownership and one async session per unit of work."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.domain.study.ports import ProfileRepository, ProgressRepository, StudyUnitOfWork
from app.infrastructure.db.repositories import SqlProfileRepository, SqlProgressRepository


def create_database_engine(url: str) -> AsyncEngine:
    """Construct without connecting; hide SQL parameters and use UTC on every connection."""
    return create_async_engine(
        url,
        echo=False,
        hide_parameters=True,
        pool_pre_ping=True,
        isolation_level="READ COMMITTED",
        connect_args={"server_settings": {"timezone": "UTC"}},
    )


@dataclass(frozen=True)
class SqlStudyUnitOfWork:
    profiles: ProfileRepository
    progress: ProgressRepository


class Database:
    def __init__(self, url: str) -> None:
        self.engine = create_database_engine(url)
        self._sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[StudyUnitOfWork]:
        """Commit only on successful exit; rollback/close on exceptions or cancellation.

        Each invocation owns a new session. No ORM objects cross the domain port.
        Constraint/connection errors propagate; the underlying transaction is
        never reused after a failure. READ COMMITTED lets a grade waiting on the
        profile lock observe its predecessor's committed event and state.
        """
        async with self._sessions.begin() as session:
            yield SqlStudyUnitOfWork(SqlProfileRepository(session), SqlProgressRepository(session))

    async def dispose(self) -> None:
        """Release pooled connections at the owning application's shutdown."""
        await self.engine.dispose()
