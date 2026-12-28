"""G3 release gate: actual PostgreSQL locks, atomic grading and durable retries."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text

from app.application.study.grade_review import (
    GradeReview,
    GradeReviewCommand,
    ProfileUnavailable,
    ReviewConflict,
)
from app.core.config import Settings
from app.domain.study.entities import LOCAL_PROFILE_ID, Rating
from app.infrastructure.content.content_index import build_content_index
from app.infrastructure.content.file_repository import FileContentRepository
from app.infrastructure.db.models import ReviewEventModel
from app.infrastructure.db.repositories import SqlProgressRepository
from app.infrastructure.db.session import Database
from app.infrastructure.scheduler.fsrs_adapter import PyFsrsScheduler
from app.main import create_app

pytestmark = [pytest.mark.anyio, pytest.mark.postgres]
NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
QUESTION = "js-promises-001"


class CountingScheduler(PyFsrsScheduler):
    def __init__(self):
        super().__init__()
        self.calls = []

    def review(self, previous, rating, reviewed_at):
        self.calls.append((previous, rating, reviewed_at))
        return super().review(previous, rating, reviewed_at)


@pytest.fixture
def grading(database: Database, public_catalog: Path):
    return GradeReview(
        FileContentRepository(build_content_index(public_catalog)),
        database,
        CountingScheduler(),
        lambda: NOW,
    )


async def count_events(database):
    async with database.engine.connect() as connection:
        return await connection.scalar(select(func.count()).select_from(ReviewEventModel))


async def concurrent_grades(database, grading, commands):
    """Hold the profile until both real sessions are observed waiting on its lock."""
    tasks = []
    try:
        async with database.transaction() as blocker:
            await blocker.profiles.lock_local()
            tasks = [asyncio.create_task(grading.execute(command)) for command in commands]
            async with asyncio.timeout(5):
                async with database.engine.connect() as monitor:
                    while True:
                        waiting = await monitor.scalar(
                            text(
                                "SELECT count(*) FROM pg_stat_activity "
                                "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                            )
                        )
                        if waiting >= len(tasks):
                            break
                        assert not any(task.done() for task in tasks), "Grade bypassed profile lock"
                        await asyncio.sleep(0.01)
                assert not any(task.done() for task in tasks)
        return await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=10)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize("rating", list(Rating))
async def test_grade_persists_real_fsrs_and_replays_after_new_factory(database, grading, rating):
    command = GradeReviewCommand(QUESTION, rating, uuid4())
    first = await grading.execute(command)
    async with database.transaction() as uow:
        state = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
        event = await uow.progress.get_event(LOCAL_PROFILE_ID, command.request_id)
        assert state.version == 1 and state.snapshot == event.state_after
        assert event.state_before is None and event.content_revision == 1
        assert event.rating == rating and event.id == first.review_event_id
        assert state.snapshot.scheduler_version == "fsrs-6.3.4"
        assert state.snapshot.last_reviewed_at == NOW
        assert state.snapshot.due_at == first.next_due_at and first.next_due_at > NOW
        assert state.updated_at.tzinfo == UTC

    restarted = Database(database.engine.url.render_as_string(hide_password=False))
    try:
        # A later clock/new adapter/factory must not change the original response.
        service = replace(grading, storage=restarted, clock=lambda: NOW + timedelta(days=1))
        with patch.object(
            PyFsrsScheduler, "review", side_effect=AssertionError("retry recalculated")
        ):
            assert await service.execute(command) == first
    finally:
        await restarted.dispose()
    assert await count_events(database) == 1


@pytest.mark.parametrize("existing", [False, True], ids=["first-card-race", "existing-card"])
async def test_parallel_distinct_requests_apply_both_transitions(database, grading, existing):
    initial = None
    if existing:
        await grading.execute(GradeReviewCommand(QUESTION, Rating.GOOD, uuid4()))
        async with database.transaction() as uow:
            initial = (await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)).snapshot
    commands = [
        GradeReviewCommand(QUESTION, rating, uuid4()) for rating in (Rating.HARD, Rating.EASY)
    ]
    results = await concurrent_grades(database, grading, commands)
    assert not any(isinstance(result, BaseException) for result in results)
    async with database.transaction() as uow:
        events = [await uow.progress.get_event(LOCAL_PROFILE_ID, c.request_id) for c in commands]
        first = next(event for event in events if event.state_before == initial)
        second = next(event for event in events if event.id != first.id)
        assert second.state_before == first.state_after
        state = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
        assert state.snapshot == second.state_after and state.version == 2 + int(existing)
        assert {r.review_event_id for r in results} == {e.id for e in events}
    assert len(grading.scheduler.calls) == await count_events(database) == 2 + int(existing)


async def test_parallel_identical_requests_schedule_and_persist_once(database, grading):
    command = GradeReviewCommand(QUESTION, Rating.GOOD, uuid4())
    results = await concurrent_grades(database, grading, [command, command])
    assert results[0] == results[1] and not isinstance(results[0], Exception)
    assert len(grading.scheduler.calls) == await count_events(database) == 1
    async with database.transaction() as uow:
        assert (await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)).version == 1


async def test_distinct_cards_share_profile_lock_and_keep_separate_state(database, grading):
    commands = [
        GradeReviewCommand(question, Rating.GOOD, uuid4())
        for question in (QUESTION, "js-promises-002")
    ]
    results = await concurrent_grades(database, grading, commands)
    assert {result.question_id for result in results} == {c.question_id for c in commands}
    async with database.transaction() as uow:
        for command in commands:
            assert (
                await uow.progress.get_state(LOCAL_PROFILE_ID, command.question_id)
            ).version == 1
    assert await count_events(database) == 2


async def test_missing_profile_is_not_recreated(database, grading):
    # Only the empty, per-test database is changed; no review history exists.
    async with database.engine.begin() as connection:
        await connection.execute(text("DELETE FROM study_profiles"))
    with pytest.raises(ProfileUnavailable):
        await grading.execute(GradeReviewCommand(QUESTION, Rating.GOOD, uuid4()))
    async with database.transaction() as uow:
        assert await uow.profiles.get_local() is None
    assert not grading.scheduler.calls and await count_events(database) == 0


async def test_corrupt_scheduler_state_preserves_history_and_request_id(database, grading):
    await grading.execute(GradeReviewCommand(QUESTION, Rating.GOOD, uuid4()))
    async with database.transaction() as uow:
        original = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
        corrupted = replace(original, snapshot=replace(original.snapshot, scheduler_version="old"))
        await uow.progress.save_state(corrupted)
    command = GradeReviewCommand(QUESTION, Rating.EASY, uuid4())
    with pytest.raises(ValueError, match="Unsupported"):
        await grading.execute(command)
    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION) == corrupted
        assert await uow.progress.get_event(LOCAL_PROFILE_ID, command.request_id) is None
        await uow.progress.save_state(original)
    assert await count_events(database) == 1
    await grading.execute(command)
    assert await count_events(database) == 2


@pytest.mark.parametrize("different_question", [False, True])
async def test_parallel_uuid_conflict_has_exactly_one_winner(database, grading, different_question):
    command = GradeReviewCommand(QUESTION, Rating.GOOD, uuid4())
    other = (
        replace(command, question_id="js-promises-002")
        if different_question
        else replace(command, rating=Rating.AGAIN)
    )
    results = await concurrent_grades(database, grading, [command, other])
    assert sum(isinstance(result, ReviewConflict) for result in results) == 1
    assert len(grading.scheduler.calls) == await count_events(database) == 1


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failure", ["before_event", "after_event", "commit"])
async def test_real_rollback_leaves_no_partial_write_and_uuid_is_retry_safe(
    database, grading, existing, failure
):
    if existing:
        await grading.execute(GradeReviewCommand(QUESTION, Rating.GOOD, uuid4()))
    async with database.transaction() as uow:
        before = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
    command = GradeReviewCommand(QUESTION, Rating.HARD, uuid4())
    original = SqlProgressRepository.add_event

    async def fail_event(repository, event):
        if failure == "before_event":
            raise RuntimeError("injected failure after state")
        await original(repository, event)
        raise RuntimeError("injected failure after event")

    if failure == "commit":
        # A deferred trigger fails at PostgreSQL COMMIT, after both writes succeeded.
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "CREATE FUNCTION reject_grade_commit() RETURNS trigger LANGUAGE plpgsql AS $$ "
                    "BEGIN RAISE EXCEPTION 'injected commit failure'; END $$"
                )
            )
            await connection.execute(
                text(
                    "CREATE CONSTRAINT TRIGGER reject_grade_commit AFTER INSERT ON review_events "
                    "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW "
                    "EXECUTE FUNCTION reject_grade_commit()"
                )
            )
        with pytest.raises(Exception, match="injected commit failure"):
            await grading.execute(command)
        async with database.engine.begin() as connection:
            await connection.execute(text("DROP TRIGGER reject_grade_commit ON review_events"))
    else:
        with (
            patch.object(SqlProgressRepository, "add_event", fail_event),
            pytest.raises(RuntimeError, match="injected"),
        ):
            await grading.execute(command)

    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION) == before
        assert await uow.progress.get_event(LOCAL_PROFILE_ID, command.request_id) is None
    assert await count_events(database) == int(existing)
    await grading.execute(command)
    assert await count_events(database) == 1 + int(existing)


async def test_alias_uses_canonical_state_without_rewriting_old_state(database, grading):
    command = GradeReviewCommand("retired-promise", Rating.GOOD, uuid4())
    original = await grading.execute(command)
    assert original.question_id == QUESTION
    assert await grading.execute(replace(command, question_id=QUESTION)) == original
    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, "retired-promise") is None
        assert (await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)).version == 1


async def test_http_real_wiring_retries_conflicts_and_rollback(database, public_catalog):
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
        payload = {"questionId": QUESTION, "rating": "good", "requestId": str(uuid4())}
        headers = {"X-Request-ID": str(uuid4()), "Origin": "http://localhost:3000"}
        first = await client.post("/api/v1/reviews/grade", json=payload, headers=headers)
        assert first.status_code == 200
        repeat = await client.post("/api/v1/reviews/grade", json=payload)
        assert repeat.json() == first.json()
        assert first.headers["x-request-id"] == headers["X-Request-ID"]
        conflict = await client.post("/api/v1/reviews/grade", json={**payload, "rating": "easy"})
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "review_request_conflict"

        retry_payload = {**payload, "requestId": str(uuid4())}
        with patch.object(SqlProgressRepository, "add_event", side_effect=RuntimeError("PRIVATE")):
            failed = await client.post("/api/v1/reviews/grade", json=retry_payload, headers=headers)
        assert failed.status_code == 500 and "PRIVATE" not in failed.text
        assert failed.json()["requestId"] == headers["X-Request-ID"]
        assert failed.headers["access-control-allow-origin"] == headers["Origin"]
        assert await count_events(database) == 1
        assert (await client.post("/api/v1/reviews/grade", json=retry_payload)).status_code == 200
        assert await count_events(database) == 2
