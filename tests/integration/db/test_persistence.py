"""Real PostgreSQL constraints and transaction behavior; no FSRS/GradeReview implementation."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from app.domain.study.entities import (
    LOCAL_PROFILE_ID,
    Rating,
    ReviewEvent,
    ReviewState,
    SchedulerSnapshot,
)
from app.infrastructure.db.models import (
    ReviewEventModel,
    ReviewStateModel,
    StudySessionItemModel,
    StudySessionModel,
)
from app.infrastructure.db.session import Database

pytestmark = [pytest.mark.anyio, pytest.mark.postgres]
NOW = datetime(2026, 12, 26, 14, 30, tzinfo=timezone(timedelta(hours=2)))


def state(question_id: str = "historical-question-001") -> ReviewState:
    return ReviewState(
        profile_id=LOCAL_PROFILE_ID,
        question_id=question_id,
        snapshot=SchedulerSnapshot(
            fsrs_card={"fixture": True, "nested": {"values": [1, None, 0.5]}},
            scheduler_version="test-fixture-v1",
            serialization_version=1,
            scheduler_parameters={"desired_retention": 0.9, "enable_fuzzing": False},
            due_at=NOW + timedelta(days=2),
            last_reviewed_at=NOW,
        ),
        updated_at=NOW,
        version=1,
    )


def event(current: ReviewState, *, rating: Rating = Rating.GOOD) -> ReviewEvent:
    return ReviewEvent(
        id=uuid4(),
        profile_id=current.profile_id,
        question_id=current.question_id,
        request_id=uuid4(),
        rating=rating,
        reviewed_at=NOW,
        content_revision=3,
        state_before=None,
        state_after=current.snapshot,
    )


@pytest.mark.parametrize("rating", list(Rating))
async def test_roundtrip_versions_utc_and_original_event(
    database: Database, rating: Rating
) -> None:
    first = state()
    fact = event(first, rating=rating)
    async with database.transaction() as uow:
        profile = await uow.profiles.get_local()
        assert profile is not None and profile.id == LOCAL_PROFILE_ID
        assert profile.timezone == "UTC" and profile.created_at.utcoffset() == timedelta(0)
        assert await uow.progress.get_state(first.profile_id, first.question_id) is None
        assert await uow.progress.get_event(first.profile_id, fact.request_id) is None
        await uow.progress.save_state(first)
        await uow.progress.add_event(fact)

    second = replace(
        first,
        version=2,
        updated_at=NOW + timedelta(hours=1),
        snapshot=replace(
            first.snapshot,
            scheduler_version="test-fixture-v2",
            serialization_version=2,
            fsrs_card={"changed": True},
            due_at=NOW + timedelta(days=4),
        ),
    )
    second_fact = replace(event(second), state_before=first.snapshot)
    async with database.transaction() as uow:
        await uow.progress.save_state(second)
        await uow.progress.add_event(second_fact)
        loaded = await uow.progress.get_state(first.profile_id, first.question_id)
        assert loaded == second
        assert loaded.updated_at.tzinfo == UTC
        assert loaded.snapshot.due_at.tzinfo == UTC
        assert await uow.progress.get_event(first.profile_id, fact.request_id) == fact
        assert await uow.progress.get_event(first.profile_id, second_fact.request_id) == second_fact
        assert await uow.progress.get_event(uuid4(), fact.request_id) is None
        assert await uow.progress.get_state(uuid4(), first.question_id) is None

    # JSON null must not replace SQL NULL on a first event's before state.
    async with database.engine.connect() as connection:
        assert await connection.scalar(
            text("SELECT state_before IS NULL FROM review_events WHERE id = :id"), {"id": fact.id}
        )
        assert await connection.scalar(text("SHOW timezone")) == "UTC"


async def test_duplicate_event_rolls_back_state_change(database: Database) -> None:
    first = state()
    fact = event(first)
    async with database.transaction() as uow:
        await uow.progress.save_state(first)
        await uow.progress.add_event(fact)
    with pytest.raises(IntegrityError):
        async with database.transaction() as uow:
            await uow.progress.save_state(replace(first, version=2))
            await uow.progress.add_event(replace(fact, id=uuid4()))
    async with database.transaction() as uow:
        assert await uow.progress.get_state(first.profile_id, first.question_id) == first
        assert await uow.progress.get_event(first.profile_id, fact.request_id) == fact


async def test_exception_rolls_back_new_state_and_event(database: Database) -> None:
    first = state()
    fact = event(first)
    with pytest.raises(RuntimeError, match="injected failure"):
        async with database.transaction() as uow:
            await uow.progress.save_state(first)
            await uow.progress.add_event(fact)
            raise RuntimeError("injected failure")
    async with database.transaction() as uow:
        assert await uow.progress.get_state(first.profile_id, first.question_id) is None
        assert await uow.progress.get_event(first.profile_id, fact.request_id) is None


async def test_concurrent_unique_conflict_rolls_back_losing_transaction(database: Database) -> None:
    request_id = uuid4()
    barrier = asyncio.Barrier(2)

    async def append(question_id: str) -> ReviewEvent | None:
        current = state(question_id)
        fact = replace(event(current), request_id=request_id)
        try:
            async with database.transaction() as uow:
                await uow.progress.save_state(current)
                await barrier.wait()
                await uow.progress.add_event(fact)
        except IntegrityError:
            return None
        return fact

    results = await asyncio.wait_for(
        asyncio.gather(append("first-question"), append("second-question")), timeout=10
    )
    winners = [fact for fact in results if fact is not None]
    assert len(winners) == 1
    winner = winners[0]
    async with database.transaction() as uow:
        assert await uow.progress.get_event(LOCAL_PROFILE_ID, request_id) == winner
        for question_id in ("first-question", "second-question"):
            persisted = await uow.progress.get_state(LOCAL_PROFILE_ID, question_id)
            assert (persisted is not None) == (question_id == winner.question_id)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE review_events SET rating = 'easy'",
        "DELETE FROM review_events",
        "TRUNCATE review_events",
    ],
)
async def test_history_is_immutable_in_postgres(database: Database, statement: str) -> None:
    fact = event(state())
    async with database.transaction() as uow:
        await uow.progress.add_event(fact)
    with pytest.raises(IntegrityError, match="review_events are immutable"):
        async with database.engine.begin() as connection:
            await connection.execute(text(statement))
    async with database.transaction() as uow:
        assert await uow.progress.get_event(fact.profile_id, fact.request_id) == fact


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", 0),
        ("serialization_version", 0),
        ("question_id", " "),
        ("scheduler_version", ""),
        ("fsrs_card", []),
        ("scheduler_parameters", []),
        ("profile_id", uuid4()),
    ],
)
async def test_state_constraints(database: Database, field: str, value: object) -> None:
    first = state()
    async with database.transaction() as uow:
        await uow.progress.save_state(first)
    with pytest.raises(IntegrityError):
        async with database.engine.begin() as connection:
            await connection.execute(ReviewStateModel.__table__.update().values({field: value}))


@pytest.mark.parametrize(
    "field,value",
    [
        ("rating", "wrong"),
        ("content_revision", 0),
        ("question_id", ""),
        ("state_after", None),
        ("state_before", []),
        ("state_after", []),
        ("profile_id", uuid4()),
    ],
)
async def test_event_constraints(database: Database, field: str, value: object) -> None:
    values = dict(
        id=uuid4(),
        profile_id=LOCAL_PROFILE_ID,
        question_id="historical-001",
        request_id=uuid4(),
        rating="good",
        reviewed_at=NOW,
        content_revision=1,
        state_before=None,
        state_after={"snapshot_version": 1},
    )
    values[field] = value
    with pytest.raises(IntegrityError):
        async with database.engine.begin() as connection:
            await connection.execute(insert(ReviewEventModel).values(values))


async def test_state_primary_key_rejects_direct_duplicate(database: Database) -> None:
    async with database.transaction() as uow:
        await uow.progress.save_state(state())
    with pytest.raises(IntegrityError):
        async with database.engine.begin() as connection:
            await connection.execute(text("INSERT INTO review_states SELECT * FROM review_states"))


async def test_naive_timestamp_is_rejected_without_changes(database: Database) -> None:
    with pytest.raises(StatementError, match="aware timestamp"):
        async with database.transaction() as uow:
            await uow.progress.save_state(replace(state(), updated_at=NOW.replace(tzinfo=None)))
    async with database.transaction() as uow:
        assert await uow.progress.get_state(LOCAL_PROFILE_ID, state().question_id) is None


async def test_session_storage_and_position_constraints(database: Database) -> None:
    session_id = uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(
            insert(StudySessionModel).values(
                id=session_id,
                profile_id=LOCAL_PROFILE_ID,
                kind="review",
                started_at=NOW,
                finished_at=None,
            )
        )
        await connection.execute(
            insert(StudySessionItemModel).values(
                session_id=session_id,
                position=0,
                question_id="historical-001",
                review_event_id=None,
            )
        )
    for values in [
        dict(position=-1, question_id="different"),
        dict(position=0, question_id="different"),
        dict(position=1, question_id="historical-001"),
    ]:
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    insert(StudySessionItemModel).values(session_id=session_id, **values)
                )
    with pytest.raises(IntegrityError):
        async with database.engine.begin() as connection:
            await connection.execute(
                StudySessionModel.__table__.update().values(finished_at=NOW - timedelta(seconds=1))
            )
    async with database.engine.connect() as connection:
        assert (
            await connection.scalar(select(StudySessionItemModel.question_id)) == "historical-001"
        )
