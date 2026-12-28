"""Transaction-scoped repositories. No method commits or invokes a scheduler."""

from copy import deepcopy
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, insert, select, true
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.study.entities import (
    LOCAL_PROFILE_ID,
    Rating,
    ReviewEvent,
    ReviewState,
    SchedulerSnapshot,
    StudyProfile,
    as_utc,
)
from app.domain.study.queries import DueReview, DueReviews, RatingDistribution, ReviewStatistics
from app.infrastructure.db.models import ReviewEventModel, ReviewStateModel, StudyProfileModel
from app.infrastructure.db.snapshots import decode_snapshot, encode_snapshot


class SqlProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_local(self) -> StudyProfile | None:
        """Return the migration-seeded profile without an implicit seed or commit."""
        row = await self._session.get(StudyProfileModel, LOCAL_PROFILE_ID)
        if row is None:
            return None
        return StudyProfile(row.id, row.display_name, row.timezone, row.created_at)

    async def lock_local(self) -> StudyProfile | None:
        """Serialize grading even before a review-state row exists (ADR-BE-004)."""
        row = await self._session.scalar(
            select(StudyProfileModel)
            .where(StudyProfileModel.id == LOCAL_PROFILE_ID)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            return None
        return StudyProfile(row.id, row.display_name, row.timezone, row.created_at)


class SqlProgressRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_due(
        self,
        profile_id: UUID,
        published_ids: tuple[str, ...],
        now: datetime,
        *,
        offset: int,
        limit: int,
    ) -> DueReviews:
        """Count and page in one statement snapshot, including out-of-range pages."""
        due = (
            select(ReviewStateModel.question_id, ReviewStateModel.due_at)
            .where(
                ReviewStateModel.profile_id == profile_id,
                ReviewStateModel.question_id.in_(published_ids),
                ReviewStateModel.due_at <= as_utc(now),
            )
            .cte("due")
        )
        total = select(func.count().label("total")).select_from(due).subquery()
        page = (
            select(due)
            .order_by(due.c.due_at, due.c.question_id)
            .offset(offset)
            .limit(limit)
            .subquery()
        )
        # A window count alone loses the total on an empty/past-end page. This
        # outer join keeps it, and one statement prevents count/page races with grades.
        rows = (
            await self._session.execute(
                select(total.c.total, page.c.question_id, page.c.due_at)
                .select_from(total)
                .outerjoin(page, true())
                .order_by(page.c.due_at, page.c.question_id)
            )
        ).all()
        return DueReviews(
            tuple(DueReview(row.question_id, row.due_at) for row in rows if row.question_id),
            rows[0].total,
        )

    async def get_statistics(
        self, profile_id: UUID, published_ids: tuple[str, ...], now: datetime
    ) -> ReviewStatistics:
        """One aggregate snapshot; no JSONB history loading, joins per card or writes."""
        due_count = (
            select(func.count())
            .select_from(ReviewStateModel)
            .where(
                ReviewStateModel.profile_id == profile_id,
                ReviewStateModel.question_id.in_(published_ids),
                ReviewStateModel.due_at <= as_utc(now),
            )
            .scalar_subquery()
        )
        row = (
            await self._session.execute(
                select(
                    func.count().filter(ReviewEventModel.rating == Rating.AGAIN).label("again"),
                    func.count().filter(ReviewEventModel.rating == Rating.HARD).label("hard"),
                    func.count().filter(ReviewEventModel.rating == Rating.GOOD).label("good"),
                    func.count().filter(ReviewEventModel.rating == Rating.EASY).label("easy"),
                    func.count(ReviewEventModel.question_id.distinct())
                    .filter(ReviewEventModel.question_id.in_(published_ids))
                    .label("reviewed"),
                    due_count.label("due"),
                ).where(ReviewEventModel.profile_id == profile_id)
            )
        ).one()
        return ReviewStatistics(
            RatingDistribution(row.again, row.hard, row.good, row.easy), row.reviewed, row.due
        )

    async def get_state(self, profile_id: UUID, question_id: str) -> ReviewState | None:
        """Read a detached domain value, refreshing any earlier read in this transaction."""
        row = await self._session.get(
            ReviewStateModel, (profile_id, question_id), populate_existing=True
        )
        if row is None:
            return None
        return ReviewState(
            profile_id=row.profile_id,
            question_id=row.question_id,
            snapshot=SchedulerSnapshot(
                fsrs_card=deepcopy(row.fsrs_card),
                scheduler_version=row.scheduler_version,
                serialization_version=row.serialization_version,
                scheduler_parameters=deepcopy(row.scheduler_parameters),
                due_at=row.due_at,
                last_reviewed_at=row.last_reviewed_at,
            ),
            updated_at=row.updated_at,
            version=row.version,
        )

    async def save_state(self, state: ReviewState) -> None:
        """Upsert within the caller's transaction; caller must serialize writers.

        This is a persistence primitive, not an atomic grading operation. Database
        errors propagate and the unit of work rolls back the entire transaction.
        """
        snapshot = state.snapshot
        statement = pg_insert(ReviewStateModel).values(
            profile_id=state.profile_id,
            question_id=state.question_id,
            fsrs_card=deepcopy(snapshot.fsrs_card),
            scheduler_version=snapshot.scheduler_version,
            serialization_version=snapshot.serialization_version,
            scheduler_parameters=deepcopy(snapshot.scheduler_parameters),
            due_at=snapshot.due_at,
            last_reviewed_at=snapshot.last_reviewed_at,
            updated_at=state.updated_at,
            version=state.version,
        )
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[ReviewStateModel.profile_id, ReviewStateModel.question_id],
                set_={
                    column.name: statement.excluded[column.name]
                    for column in ReviewStateModel.__table__.columns
                    if not column.primary_key
                },
            )
        )

    async def get_event(self, profile_id: UUID, request_id: UUID) -> ReviewEvent | None:
        """Read the original fact, including historical versions and due timestamp."""
        row = await self._session.scalar(
            select(ReviewEventModel).where(
                ReviewEventModel.profile_id == profile_id,
                ReviewEventModel.request_id == request_id,
            )
        )
        if row is None:
            return None
        return ReviewEvent(
            id=row.id,
            profile_id=row.profile_id,
            question_id=row.question_id,
            request_id=row.request_id,
            rating=Rating(row.rating),
            reviewed_at=row.reviewed_at,
            content_revision=row.content_revision,
            state_before=None if row.state_before is None else decode_snapshot(row.state_before),
            state_after=decode_snapshot(row.state_after),
        )

    async def add_event(self, event: ReviewEvent) -> None:
        """Append only; uniqueness failures propagate, never overwrite an earlier fact."""
        await self._session.execute(
            insert(ReviewEventModel).values(
                id=event.id,
                profile_id=event.profile_id,
                question_id=event.question_id,
                request_id=event.request_id,
                rating=event.rating.value,
                reviewed_at=event.reviewed_at,
                content_revision=event.content_revision,
                state_before=(
                    None if event.state_before is None else encode_snapshot(event.state_before)
                ),
                state_after=encode_snapshot(event.state_after),
            )
        )
