"""GradeReview orchestration through fake ports, without file/DB/scheduler I/O."""

from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.application.content.catalog import CatalogNotFound
from app.application.study.grade_review import (
    GradeReview,
    GradeReviewCommand,
    ProfileUnavailable,
    ReviewConflict,
)
from app.domain.content.entities import Question
from app.domain.content.ports import ContentRepository
from app.domain.study.entities import LOCAL_PROFILE_ID, Rating, SchedulerSnapshot, StudyProfile
from app.domain.study.ports import ReviewScheduler

pytestmark = pytest.mark.anyio
NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)


class FakeStorage:
    def __init__(self):
        self.profile = StudyProfile(LOCAL_PROFILE_ID, "Local", "Europe/Kyiv", NOW)
        self.profiles = self.progress = self
        self.states = {}
        self.events = {}
        self.calls = []
        self.failure = None
        self.locked = False

    @asynccontextmanager
    async def transaction(self):
        self.calls.append("begin")
        saved = deepcopy((self.states, self.events))
        try:
            yield self
            self.calls.append("commit")
            if self.failure == "commit":
                raise RuntimeError("injected commit failure")
        except BaseException:
            self.states, self.events = saved
            self.calls.append("rollback")
            raise
        finally:
            self.locked = False

    async def lock_local(self):
        self.calls.append("lock")
        self.locked = True
        return self.profile

    async def get_event(self, profile_id, request_id):
        assert self.locked
        self.calls.append("get_event")
        return self.events.get((profile_id, request_id))

    async def get_state(self, profile_id, question_id):
        assert self.locked
        self.calls.append("get_state")
        return self.states.get((profile_id, question_id))

    async def save_state(self, state):
        assert self.locked
        self.calls.append("save_state")
        self.states[state.profile_id, state.question_id] = deepcopy(state)

    async def add_event(self, event):
        assert self.locked
        self.calls.append("add_event")
        if self.failure == "event":
            raise RuntimeError("injected event failure")
        self.events[event.profile_id, event.request_id] = deepcopy(event)


@pytest.fixture
def setup_grade():
    content = Mock(spec=ContentRepository)
    content.get_published_question.return_value = Mock(
        spec=Question, id="q-one", content_revision=3
    )
    storage = FakeStorage()
    scheduler = Mock(spec=ReviewScheduler)
    scheduler.review.return_value = SchedulerSnapshot(
        {"fixture": True}, "fake-1", 1, {}, NOW + timedelta(days=1), NOW
    )

    def clock():
        assert storage.locked
        storage.calls.append("clock")
        return NOW

    return GradeReview(content, storage, scheduler, clock), storage, scheduler, content


@pytest.mark.parametrize("rating", list(Rating))
async def test_new_grade_orders_lock_checks_clock_writes_and_commit(setup_grade, rating):
    grade, storage, scheduler, _ = setup_grade
    command = GradeReviewCommand("q-one", rating, uuid4())
    result = await grade.execute(command)
    assert storage.calls == [
        "begin",
        "lock",
        "get_event",
        "get_state",
        "clock",
        "save_state",
        "add_event",
        "commit",
    ]
    scheduler.review.assert_called_once_with(None, rating, NOW)
    event = storage.events[LOCAL_PROFILE_ID, command.request_id]
    state = storage.states[LOCAL_PROFILE_ID, "q-one"]
    assert state.version == 1 and state.snapshot == event.state_after
    assert event.content_revision == 3 and event.state_before is None
    assert result.review_event_id == event.id and result.next_due_at == state.snapshot.due_at


async def test_retry_returns_original_even_after_later_grade_and_revision_change(setup_grade):
    grade, storage, scheduler, content = setup_grade
    first = GradeReviewCommand("q-one", Rating.GOOD, uuid4())
    original = await grade.execute(first)
    before = deepcopy(storage.states[LOCAL_PROFILE_ID, "q-one"])
    scheduler.review.return_value = replace(before.snapshot, due_at=NOW + timedelta(days=5))
    await grade.execute(replace(first, rating=Rating.EASY, request_id=uuid4()))
    scheduler.review.assert_called_with(before.snapshot, Rating.EASY, NOW)
    content.get_published_question.return_value.content_revision = 4
    storage.calls.clear()
    assert await grade.execute(first) == original
    assert storage.calls == ["begin", "lock", "get_event", "commit"]
    assert scheduler.review.call_count == 2 and len(storage.events) == 2
    assert storage.states[LOCAL_PROFILE_ID, "q-one"].version == 2


@pytest.mark.parametrize("field", ["rating", "question"])
async def test_conflicting_uuid_has_no_scheduler_call_or_write(setup_grade, field):
    grade, storage, scheduler, content = setup_grade
    command = GradeReviewCommand("q-one", Rating.GOOD, uuid4())
    await grade.execute(command)
    if field == "rating":
        command = replace(command, rating=Rating.AGAIN)
    else:
        content.get_published_question.return_value.id = "q-two"
        command = replace(command, question_id="q-two")
    with pytest.raises(ReviewConflict):
        await grade.execute(command)
    assert scheduler.review.call_count == 1 and len(storage.events) == 1


async def test_alias_uses_canonical_state_and_is_an_identical_retry(setup_grade):
    grade, storage, scheduler, _ = setup_grade
    command = GradeReviewCommand("retired-one", Rating.GOOD, uuid4())
    original = await grade.execute(command)
    assert original.question_id == "q-one"
    assert await grade.execute(replace(command, question_id="q-one")) == original
    assert set(storage.states) == {(LOCAL_PROFILE_ID, "q-one")}
    assert scheduler.review.call_count == 1


async def test_missing_content_never_opens_database(setup_grade):
    grade, storage, scheduler, content = setup_grade
    content.get_published_question.return_value = None
    with pytest.raises(CatalogNotFound):
        await grade.execute(GradeReviewCommand("missing", Rating.GOOD, uuid4()))
    assert storage.calls == []
    scheduler.review.assert_not_called()


async def test_missing_profile_is_not_implicitly_seeded(setup_grade):
    grade, storage, scheduler, _ = setup_grade
    storage.profile = None
    with pytest.raises(ProfileUnavailable):
        await grade.execute(GradeReviewCommand("q-one", Rating.GOOD, uuid4()))
    assert storage.calls == ["begin", "lock", "rollback"]
    scheduler.review.assert_not_called()


@pytest.mark.parametrize("failure", ["scheduler", "event", "commit"])
async def test_failure_rolls_back_and_same_uuid_can_retry(setup_grade, failure):
    grade, storage, scheduler, _ = setup_grade
    command = GradeReviewCommand("q-one", Rating.GOOD, uuid4())
    if failure == "scheduler":
        scheduler.review.side_effect = RuntimeError("injected scheduler failure")
    storage.failure = failure
    with pytest.raises(RuntimeError, match="injected"):
        await grade.execute(command)
    assert not storage.states and not storage.events
    assert storage.calls[-1] == "rollback"
    storage.failure = None
    scheduler.review.side_effect = None
    await grade.execute(command)
    assert len(storage.states) == len(storage.events) == 1
