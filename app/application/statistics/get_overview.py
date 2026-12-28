"""All-time persisted recall facts and coverage of the current public catalog."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.application.study.grade_review import ProfileUnavailable, utc_now
from app.domain.content.ports import ContentRepository
from app.domain.study.entities import as_utc
from app.domain.study.ports import StudyUnitOfWorkFactory
from app.domain.study.queries import RatingDistribution


@dataclass(frozen=True, slots=True)
class Coverage:
    reviewed_questions: int
    published_questions: int
    ratio: float | None


@dataclass(frozen=True, slots=True)
class StatisticsOverview:
    total_attempts: int
    rating_distribution: RatingDistribution
    coverage: Coverage
    due_count: int


@dataclass(frozen=True, slots=True)
class GetStatisticsOverview:
    content: ContentRepository
    storage: StudyUnitOfWorkFactory
    clock: Callable[[], datetime] = utc_now

    async def execute(self) -> StatisticsOverview:
        """Return all saved attempts/ratings and current published coverage/due.

        Repeated events for one ID contribute once to coverage, across revisions.
        Historical retired IDs contribute only to attempts/ratings, not coverage
        of a replacement. An empty catalog has an undefined (null) ratio.
        No I/O beyond ports and no writes; missing seed raises ProfileUnavailable.
        Storage failures propagate, never becoming fabricated zero statistics.
        """
        published_ids = tuple(question.id for question in self.content.list_questions())
        async with self.storage.transaction() as uow:
            profile = await uow.profiles.get_local()
            if profile is None:
                raise ProfileUnavailable
            result = await uow.progress.get_statistics(
                profile.id, published_ids, as_utc(self.clock())
            )
        published_count = len(published_ids)
        return StatisticsOverview(
            total_attempts=result.rating_distribution.total,
            rating_distribution=result.rating_distribution,
            coverage=Coverage(
                reviewed_questions=result.reviewed_questions,
                published_questions=published_count,
                ratio=result.reviewed_questions / published_count if published_count else None,
            ),
            due_count=result.due_count,
        )
