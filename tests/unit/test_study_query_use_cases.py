"""Read use cases through fake ports: no database, files or scheduler."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from zoneinfo import ZoneInfo

import pytest

from app.application.content.catalog import Pagination
from app.application.statistics.get_overview import Coverage, GetStatisticsOverview
from app.application.study.grade_review import ProfileUnavailable
from app.application.study.list_due_reviews import ListDueReviews
from app.domain.content.entities import Question
from app.domain.content.ports import ContentRepository
from app.domain.study.entities import LOCAL_PROFILE_ID, StudyProfile
from app.domain.study.ports import ProfileRepository, ProgressRepository
from app.domain.study.queries import DueReview, DueReviews, RatingDistribution, ReviewStatistics

pytestmark = pytest.mark.anyio
NOW = datetime(2026, 12, 27, 23, 59, tzinfo=UTC)


class FakeReadStorage:
    def __init__(self):
        self.profiles = AsyncMock(spec=ProfileRepository)
        self.progress = AsyncMock(spec=ProgressRepository)
        self.profiles.get_local.return_value = StudyProfile(
            LOCAL_PROFILE_ID, "Local", "Europe/Kyiv", NOW
        )
        self.progress.list_due.return_value = DueReviews((), 0)
        self.progress.get_statistics.return_value = ReviewStatistics(RatingDistribution(), 0, 0)

    @asynccontextmanager
    async def transaction(self):
        yield self

    def assert_no_writes(self):
        self.profiles.lock_local.assert_not_called()
        self.progress.save_state.assert_not_called()
        self.progress.add_event.assert_not_called()


@pytest.fixture
def queries():
    content = Mock(spec=ContentRepository)
    content.list_questions.return_value = tuple(
        Mock(spec=Question, id=question_id) for question_id in ("q-one", "q-two", "q-three")
    )
    storage = FakeReadStorage()
    clock = Mock(return_value=NOW)
    return SimpleNamespace(
        content=content,
        storage=storage,
        clock=clock,
        due=ListDueReviews(content, storage, clock),
        overview=GetStatisticsOverview(content, storage, clock),
    )


async def test_due_forwards_visibility_time_and_bounds_without_resolving_aliases(queries):
    queries.storage.progress.list_due.return_value = DueReviews((DueReview("q-two", NOW),), 2)
    result = await queries.due.execute(Pagination(1, 1))
    assert result.total == 2 and result.offset == result.limit == 1
    assert result.items[0].question is queries.content.list_questions.return_value[1]
    assert result.items[0].due_at == NOW
    queries.storage.progress.list_due.assert_awaited_once_with(
        LOCAL_PROFILE_ID, ("q-one", "q-two", "q-three"), NOW, offset=1, limit=1
    )
    queries.content.get_published_question.assert_not_called()
    queries.clock.assert_called_once()
    queries.storage.assert_no_writes()


async def test_new_cards_never_become_due_or_reviewed_without_persisted_facts(queries):
    assert (await queries.due.execute(Pagination())).items == ()
    overview = await queries.overview.execute()
    assert overview.total_attempts == overview.due_count == 0
    assert overview.coverage == Coverage(0, 3, 0.0)
    assert overview.rating_distribution == RatingDistribution()
    queries.storage.assert_no_writes()


@pytest.mark.parametrize("published,reviewed,ratio", [(0, 0, None), (2, 1, 0.5), (1, 1, 1.0)])
async def test_coverage_uses_current_denominator_and_preserves_all_time_counts(
    queries, published, reviewed, ratio
):
    queries.content.list_questions.return_value = queries.content.list_questions.return_value[
        :published
    ]
    ratings = RatingDistribution(2, 1, 3, 4)
    queries.storage.progress.get_statistics.return_value = ReviewStatistics(ratings, reviewed, 0)
    result = await queries.overview.execute()
    assert result.total_attempts == 10
    assert result.rating_distribution == ratings
    assert result.coverage == Coverage(reviewed, published, ratio)
    queries.clock.assert_called_once()
    queries.storage.assert_no_writes()


@pytest.mark.parametrize("zone", ["UTC", "Europe/Kyiv", "America/Los_Angeles"])
async def test_profile_timezone_does_not_move_instant_or_use_end_of_day(queries, zone):
    queries.clock.return_value = NOW.astimezone(ZoneInfo(zone))
    queries.storage.profiles.get_local.return_value = StudyProfile(
        LOCAL_PROFILE_ID, "Local", zone, NOW
    )
    await queries.due.execute(Pagination())
    await queries.overview.execute()
    for method in (queries.storage.progress.list_due, queries.storage.progress.get_statistics):
        instant = method.call_args.args[2]
        assert instant == NOW and instant.tzinfo == UTC


@pytest.mark.parametrize("method", ["due", "overview"])
@pytest.mark.parametrize("failure", ["missing_profile", "storage", "naive_clock"])
async def test_read_failures_propagate_instead_of_fabricating_empty_results(
    queries, method, failure
):
    expected = RuntimeError
    if failure == "missing_profile":
        queries.storage.profiles.get_local.return_value = None
        expected = ProfileUnavailable
    elif failure == "naive_clock":
        queries.clock.return_value = NOW.replace(tzinfo=None)
        expected = ValueError
    else:
        queries.storage.progress.list_due.side_effect = RuntimeError("storage failed")
        queries.storage.progress.get_statistics.side_effect = RuntimeError("storage failed")
    with pytest.raises(expected):
        if method == "due":
            await queries.due.execute(Pagination())
        else:
            await queries.overview.execute()
    if failure != "storage":
        queries.storage.progress.list_due.assert_not_called()
        queries.storage.progress.get_statistics.assert_not_called()
    queries.storage.assert_no_writes()
