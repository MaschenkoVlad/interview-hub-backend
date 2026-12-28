"""Current actionable queue, combining stored dates with the content snapshot."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.application.content.catalog import Page, Pagination
from app.application.study.grade_review import ProfileUnavailable, utc_now
from app.domain.content.entities import Question
from app.domain.content.ports import ContentRepository
from app.domain.study.entities import as_utc
from app.domain.study.ports import StudyUnitOfWorkFactory


@dataclass(frozen=True, slots=True)
class DueQuestion:
    question: Question
    due_at: datetime


@dataclass(frozen=True, slots=True)
class ListDueReviews:
    content: ContentRepository
    storage: StudyUnitOfWorkFactory
    clock: Callable[[], datetime] = utc_now

    async def execute(self, pagination: Pagination) -> Page[DueQuestion]:
        """Return a bounded published queue ordered by due time then immutable ID.

        Read only: no profile lock, scheduler call or initial state creation.
        Sample an aware clock once; timezone/day boundaries do not change due.
        Missing seed raises ProfileUnavailable; storage failures propagate.
        Retired/aliased historical states stay stored but are not actionable.
        """
        questions = {question.id: question for question in self.content.list_questions()}
        async with self.storage.transaction() as uow:
            profile = await uow.profiles.get_local()
            if profile is None:
                raise ProfileUnavailable
            result = await uow.progress.list_due(
                profile.id,
                tuple(questions),
                as_utc(self.clock()),
                offset=pagination.offset,
                limit=pagination.limit,
            )
        return Page(
            tuple(DueQuestion(questions[item.question_id], item.due_at) for item in result.items),
            result.total,
            pagination.offset,
            pagination.limit,
        )
