"""Transaction-scoped async storage contracts. See ADR-BE-003."""

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.study.entities import (
    Rating,
    ReviewEvent,
    ReviewState,
    SchedulerSnapshot,
    StudyProfile,
)
from app.domain.study.queries import DueReviews, ReviewStatistics


class ReviewScheduler(Protocol):
    def review(
        self, previous: SchedulerSnapshot | None, rating: Rating, reviewed_at: datetime
    ) -> SchedulerSnapshot:
        """Calculate one transition without I/O or mutating the previous snapshot.

        None initializes a new card. Reject unsupported/corrupt snapshots and
        naive or backwards timestamps; persist the returned metadata unchanged.
        """
        ...


class ProfileRepository(Protocol):
    async def get_local(self) -> StudyProfile | None:
        """Read the seeded profile; never create it implicitly."""
        ...

    async def lock_local(self) -> StudyProfile | None:
        """Lock the seeded profile until transaction exit, before reading progress.

        This serializes all local grades, including creation of the first state.
        Return None if migrations have not seeded the profile; never seed here.
        """
        ...


class ProgressRepository(Protocol):
    async def list_due(
        self,
        profile_id: UUID,
        published_ids: tuple[str, ...],
        now: datetime,
        *,
        offset: int,
        limit: int,
    ) -> DueReviews:
        """Read states with exact published IDs and due_at <= aware now.

        Sort by (due_at, question_id) ascending before bounded pagination.
        Items and pre-pagination total share one DB snapshot, even past the end.
        Never initialize new states or resolve/merge retired IDs.
        """
        ...

    async def get_statistics(
        self, profile_id: UUID, published_ids: tuple[str, ...], now: datetime
    ) -> ReviewStatistics:
        """Aggregate one DB snapshot without loading historical event bodies.

        Ratings count all saved profile events, including retired IDs. Coverage
        counts distinct event question IDs intersecting exact published IDs.
        Due count uses the same visibility and inclusive cutoff as list_due.
        """
        ...

    async def get_state(self, profile_id: UUID, question_id: str) -> ReviewState | None: ...

    async def save_state(self, state: ReviewState) -> None:
        """Insert/replace state in the current transaction, without committing.

        Callers must serialize writers before replacing state. This storage
        primitive alone does not provide GradeReview concurrency semantics.
        """
        ...

    async def get_event(self, profile_id: UUID, request_id: UUID) -> ReviewEvent | None: ...

    async def add_event(self, event: ReviewEvent) -> None:
        """Append a fact; duplicate keys fail and require transaction rollback."""
        ...


class StudyUnitOfWork(Protocol):
    @property
    def profiles(self) -> ProfileRepository: ...

    @property
    def progress(self) -> ProgressRepository: ...


class StudyUnitOfWorkFactory(Protocol):
    def transaction(self) -> AbstractAsyncContextManager[StudyUnitOfWork]:
        """Open isolated repositories; commit on success, roll back on failure.

        Storage failures propagate. A successful exit, not a write method's
        return, confirms durability. Never share a transaction across tasks.
        """
        ...
