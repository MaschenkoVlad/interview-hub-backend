"""B-08 reads over isolated PostgreSQL, including real grading and app restart."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, insert, select, text, update

from app.application.content.catalog import Pagination
from app.application.statistics.get_overview import Coverage, GetStatisticsOverview
from app.application.study.list_due_reviews import ListDueReviews
from app.core.config import Settings
from app.domain.study.entities import (
    LOCAL_PROFILE_ID,
    Rating,
    ReviewEvent,
    ReviewState,
    SchedulerSnapshot,
)
from app.domain.study.queries import RatingDistribution
from app.infrastructure.content.content_index import build_content_index
from app.infrastructure.content.file_repository import FileContentRepository
from app.infrastructure.db.models import ReviewEventModel, ReviewStateModel, StudyProfileModel
from app.infrastructure.scheduler.fsrs_adapter import PyFsrsScheduler
from app.main import create_app

pytestmark = [pytest.mark.anyio, pytest.mark.postgres]
NOW = datetime(2026, 12, 27, 23, 59, 59, tzinfo=UTC)
QUESTION = "js-promises-001"
OTHER = "js-promises-002"
EARLIER = "js-event-loop-001"
DUE = "/api/v1/reviews/due"
OVERVIEW = "/api/v1/statistics/overview"


@pytest.fixture
def content(public_catalog):
    return FileContentRepository(build_content_index(public_catalog))


async def save_fact(database, question_id, due_at, rating=Rating.GOOD, profile_id=LOCAL_PROFILE_ID):
    """Opaque read fixture: queries must not need the scheduler's card decoder."""
    reviewed_at = NOW - timedelta(days=1)
    snapshot = SchedulerSnapshot({"fixture": True}, "read-fixture-1", 1, {}, due_at, reviewed_at)
    async with database.transaction() as uow:
        await uow.progress.save_state(
            ReviewState(profile_id, question_id, snapshot, reviewed_at, 1)
        )
        await uow.progress.add_event(
            ReviewEvent(
                uuid4(), profile_id, question_id, uuid4(), rating, reviewed_at, 1, None, snapshot
            )
        )


@pytest.mark.parametrize("published", [False, True])
async def test_empty_history_does_not_mark_new_cards_overdue(database, content, published):
    if not published:
        content = FileContentRepository(replace(content.index, by_id={}))
    due = await ListDueReviews(content, database, lambda: NOW).execute(Pagination())
    overview = await GetStatisticsOverview(content, database, lambda: NOW).execute()
    assert due.items == () and due.total == overview.due_count == 0
    assert overview.total_attempts == 0 and overview.rating_distribution == RatingDistribution()
    assert overview.coverage == Coverage(0, 3 if published else 0, 0.0 if published else None)
    async with database.engine.connect() as connection:
        assert (await connection.execute(select(ReviewStateModel))).all() == []
        assert (await connection.execute(select(ReviewEventModel))).all() == []


async def test_due_inclusive_microsecond_boundary_order_filter_before_page_and_totals(
    database, content
):
    await save_fact(database, QUESTION, NOW)
    await save_fact(database, OTHER, NOW)
    await save_fact(database, EARLIER, NOW - timedelta(microseconds=1))
    # Hidden/missing/aliased rows sort first but must never consume page slots.
    for question_id in (
        "hidden-draft",
        "hidden-review",
        "hidden-archived",
        "retired-promise",
        "missing",
    ):
        await save_fact(database, question_id, NOW - timedelta(days=2))
    service = ListDueReviews(content, database, lambda: NOW)
    page = await service.execute(Pagination())
    assert [item.question.id for item in page.items] == [EARLIER, QUESTION, OTHER]
    assert page.total == 3
    assert all(item.due_at.tzinfo == UTC for item in page.items)
    for offset in (0, 1, 2, 3, 100):
        limited = await service.execute(Pagination(offset, 1))
        assert limited.items == page.items[offset : offset + 1] and limited.total == 3
    before = replace(service, clock=lambda: NOW - timedelta(microseconds=1))
    assert [item.question.id for item in (await before.execute(Pagination())).items] == [EARLIER]


async def test_statistics_count_events_once_per_attempt_and_coverage_once_per_current_id(
    database, content
):
    await save_fact(database, QUESTION, NOW, Rating.AGAIN)
    await save_fact(database, QUESTION, NOW, Rating.HARD)
    await save_fact(database, OTHER, NOW + timedelta(microseconds=1), Rating.EASY)
    await save_fact(database, "retired-promise", NOW - timedelta(days=1), Rating.GOOD)
    await save_fact(database, "missing", NOW - timedelta(days=1), Rating.GOOD)
    other_profile = uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(
            insert(StudyProfileModel).values(
                id=other_profile, display_name="Other", timezone="UTC", created_at=NOW
            )
        )
    await save_fact(database, EARLIER, NOW, Rating.EASY, profile_id=other_profile)
    overview = await GetStatisticsOverview(content, database, lambda: NOW).execute()
    assert overview.total_attempts == 5
    assert overview.rating_distribution == RatingDistribution(1, 1, 2, 1)
    assert overview.coverage == Coverage(2, 3, 2 / 3)
    due = await ListDueReviews(content, database, lambda: NOW).execute(Pagination())
    assert overview.due_count == due.total == 1
    assert [item.question.id for item in due.items] == [QUESTION]


async def test_alias_history_never_marks_replacement_reviewed_or_due(database, content):
    await save_fact(database, "retired-promise", NOW, Rating.AGAIN)
    overview = await GetStatisticsOverview(content, database, lambda: NOW).execute()
    assert overview.total_attempts == 1 and overview.rating_distribution.again == 1
    assert overview.coverage == Coverage(0, 3, 0.0) and overview.due_count == 0
    assert (await ListDueReviews(content, database, lambda: NOW).execute(Pagination())).items == ()
    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, "retired-promise") is not None
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION) is None


@pytest.mark.parametrize(
    "instant,zone",
    [
        (NOW, "UTC"),
        (NOW, "Europe/Kyiv"),
        (NOW, "America/Los_Angeles"),
        (datetime(2026, 10, 25, 0, 59, 59, tzinfo=UTC), "Europe/Kyiv"),
        (datetime(2026, 10, 25, 1, 0, 0, tzinfo=UTC), "Europe/Kyiv"),
    ],
)
async def test_due_uses_instants_across_midnight_and_dst(database, content, instant, zone):
    async with database.engine.begin() as connection:
        await connection.execute(update(StudyProfileModel).values(timezone=zone))
    await save_fact(database, QUESTION, instant.astimezone(ZoneInfo(zone)))
    await save_fact(database, OTHER, instant + timedelta(microseconds=1))
    clock = lambda: instant.astimezone(ZoneInfo(zone))  # noqa: E731
    due = await ListDueReviews(content, database, clock).execute(Pagination())
    overview = await GetStatisticsOverview(content, database, clock).execute()
    assert [item.question.id for item in due.items] == [QUESTION]
    assert due.items[0].due_at == instant and due.items[0].due_at.tzinfo == UTC
    assert due.total == overview.due_count == 1


async def test_reads_use_bounded_projection_and_constant_query_count(database, content):
    await save_fact(database, QUESTION, NOW)
    statements = []

    def capture(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement.lower())

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        await ListDueReviews(content, database, lambda: NOW).execute(Pagination(100, 1))
        await GetStatisticsOverview(content, database, lambda: NOW).execute()
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)
    # Each use case reads the profile, then one snapshot-consistent SQL projection.
    assert len(statements) == 4
    assert all("for update" not in statement for statement in statements)
    assert all(
        "fsrs_card" not in statement and "state_after" not in statement for statement in statements
    )
    assert "limit" in statements[1] and "offset" in statements[1]


async def test_real_http_grade_retry_then_restart_restores_queue_and_history(
    database, public_catalog, monkeypatch
):
    settings = Settings(
        content_dir=public_catalog,
        database_url=database.engine.url.render_as_string(hide_password=False),
    )
    payload = {"questionId": "retired-promise", "rating": "good", "requestId": str(uuid4())}
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        app.state.grade_review = replace(app.state.grade_review, clock=lambda: NOW)
        app.state.due_reviews = replace(app.state.due_reviews, clock=lambda: NOW)
        assert (await client.get(DUE)).json()["total"] == 0
        first = await client.post("/api/v1/reviews/grade", json=payload)
        assert first.status_code == 200 and first.json()["questionId"] == QUESTION
        assert (await client.post("/api/v1/reviews/grade", json=payload)).json() == first.json()
        assert (await client.get(OVERVIEW)).json()["totalAttempts"] == 1
        assert (await client.get(DUE)).json()["total"] == 0
        next_due = datetime.fromisoformat(first.json()["nextDueAt"])

    restarted = create_app(settings)
    # Neither read may decode/recompute a schedule, including after restart.
    monkeypatch.setattr(
        PyFsrsScheduler, "review", Mock(side_effect=AssertionError("read scheduled"))
    )
    async with (
        restarted.router.lifespan_context(restarted),
        AsyncClient(transport=ASGITransport(app=restarted), base_url="http://test") as client,
    ):
        restarted.state.due_reviews = replace(restarted.state.due_reviews, clock=lambda: next_due)
        restarted.state.statistics_overview = replace(
            restarted.state.statistics_overview, clock=lambda: next_due
        )
        due = (await client.get(DUE)).json()
        assert due["total"] == 1 and due["items"][0]["question"]["id"] == QUESTION
        assert due["items"][0]["dueAt"] == first.json()["nextDueAt"]
        overview = (await client.get(OVERVIEW)).json()
        assert overview == {
            "totalAttempts": 1,
            "ratingDistribution": {"again": 0, "hard": 0, "good": 1, "easy": 0},
            "coverage": {"reviewedQuestions": 1, "publishedQuestions": 3, "ratio": 1 / 3},
            "dueCount": 1,
        }


async def test_publication_revision_moves_and_archival_change_only_current_coverage(
    database, public_catalog, content
):
    await save_fact(database, QUESTION, NOW)
    service = GetStatisticsOverview(content, database, lambda: NOW)
    assert (await service.execute()).coverage == Coverage(1, 3, 1 / 3)
    path = next(public_catalog.rglob(f"{QUESTION}.md"))
    path.write_text(path.read_text().replace("content_revision: 1", "content_revision: 2"))
    path.rename(path.with_name("renamed.md"))
    moved = FileContentRepository(build_content_index(public_catalog))
    assert (await replace(service, content=moved).execute()).coverage == Coverage(1, 3, 1 / 3)

    # Remove an unseen card from the public index, using only this temporary corpus.
    unseen = next(public_catalog.rglob(f"{EARLIER}.md"))
    unseen.write_text(unseen.read_text().replace("status: published", "status: review"))
    smaller = FileContentRepository(build_content_index(public_catalog))
    assert (await replace(service, content=smaller).execute()).coverage == Coverage(1, 2, 0.5)
    unseen.write_text(unseen.read_text().replace("status: review", "status: published"))
    restored = FileContentRepository(build_content_index(public_catalog))
    assert (await replace(service, content=restored).execute()).coverage == Coverage(1, 3, 1 / 3)

    # Archive all remaining cards; remove aliases to avoid invalid publication references.
    (public_catalog / "aliases.yaml").write_text("aliases: []\n")
    for card in (public_catalog / "questions").rglob("*.md"):
        card.write_text(card.read_text().replace("status: published", "status: archived"))
    archived = FileContentRepository(build_content_index(public_catalog))
    result = await replace(service, content=archived).execute()
    assert result.total_attempts == 1 and result.coverage == Coverage(0, 0, None)
    assert result.due_count == 0
    assert (await ListDueReviews(archived, database, lambda: NOW).execute(Pagination())).total == 0
    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION) is not None


async def test_http_missing_profile_is_503_without_implicit_seed(database, public_catalog):
    async with database.engine.begin() as connection:
        await connection.execute(text("DELETE FROM study_profiles"))
    app = create_app(
        Settings(
            content_dir=public_catalog,
            database_url=database.engine.url.render_as_string(hide_password=False),
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        for path in (DUE, OVERVIEW):
            response = await client.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "profile_unavailable"
    async with database.transaction() as uow:
        assert await uow.profiles.get_local() is None
