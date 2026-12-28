"""Atomic recall grading; concurrency and retry policy are in ADR-BE-004."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.content.catalog import CatalogNotFound
from app.domain.content.ports import ContentRepository
from app.domain.study.entities import Rating, ReviewEvent, ReviewState, as_utc
from app.domain.study.ports import ReviewScheduler, StudyUnitOfWorkFactory


class ReviewConflict(Exception):
    """The request UUID already belongs to a different canonical question/rating."""


class ProfileUnavailable(Exception):
    """The migration-seeded local profile is missing."""


@dataclass(frozen=True, slots=True)
class GradeReviewCommand:
    question_id: str
    rating: Rating
    request_id: UUID


@dataclass(frozen=True, slots=True)
class GradeReviewResult:
    question_id: str
    rating: Rating
    reviewed_at: datetime
    next_due_at: datetime
    review_event_id: UUID

    @classmethod
    def from_event(cls, event: ReviewEvent) -> "GradeReviewResult":
        return cls(
            event.question_id, event.rating, event.reviewed_at, event.state_after.due_at, event.id
        )


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class GradeReview:
    content: ContentRepository
    storage: StudyUnitOfWorkFactory
    scheduler: ReviewScheduler
    clock: Callable[[], datetime] = utc_now

    async def execute(self, command: GradeReviewCommand) -> GradeReviewResult:
        """Grade a published ID/alias, returning only after transaction commit.

        Lock the local profile before any progress read. Identical canonical
        payloads replay the event; conflicting UUID reuse raises ReviewConflict.
        Missing content/profile raises CatalogNotFound/ProfileUnavailable.
        Scheduler/storage/commit errors propagate and roll back both writes.
        Time is sampled under the lock; retries never invoke the scheduler.
        """
        question = self.content.get_published_question(command.question_id)
        if question is None:
            raise CatalogNotFound

        async with self.storage.transaction() as uow:
            profile = await uow.profiles.lock_local()
            if profile is None:
                raise ProfileUnavailable
            event = await uow.progress.get_event(profile.id, command.request_id)
            if event is not None:
                if event.question_id != question.id or event.rating != command.rating:
                    raise ReviewConflict
            else:
                state = await uow.progress.get_state(profile.id, question.id)
                before = None if state is None else state.snapshot
                reviewed_at = as_utc(self.clock())
                after = self.scheduler.review(before, command.rating, reviewed_at)
                event = ReviewEvent(
                    id=uuid4(),
                    profile_id=profile.id,
                    question_id=question.id,
                    request_id=command.request_id,
                    rating=command.rating,
                    reviewed_at=reviewed_at,
                    content_revision=question.content_revision,
                    state_before=before,
                    state_after=after,
                )
                await uow.progress.save_state(
                    ReviewState(
                        profile.id,
                        question.id,
                        after,
                        reviewed_at,
                        version=1 if state is None else state.version + 1,
                    )
                )
                await uow.progress.add_event(event)
        # Context exit commits; returning inside the write methods is not durability.
        return GradeReviewResult.from_event(event)
