"""Fixed native Py-FSRS 6.3.4 outputs, independent of HTTP and persistence."""

import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pytest
from fsrs import Card, Scheduler

from app.domain.study.entities import Rating, SchedulerSnapshot
from app.infrastructure.scheduler.fsrs_adapter import PyFsrsScheduler

FIXTURE = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures/scheduler/fsrs-6.3.4.json").read_text()
)
NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)


def assert_snapshot(snapshot: SchedulerSnapshot, case: dict) -> None:
    assert snapshot.fsrs_card == case["card"]
    assert snapshot.due_at == datetime.fromisoformat(case["card"]["due"])
    assert snapshot.last_reviewed_at == datetime.fromisoformat(case["reviewed_at"])
    assert snapshot.scheduler_version == FIXTURE["scheduler_version"]
    assert snapshot.serialization_version == FIXTURE["serialization_version"]
    assert snapshot.scheduler_parameters == FIXTURE["scheduler_parameters"]
    assert snapshot.due_at.tzinfo == UTC
    assert Card.from_json(json.dumps(snapshot.fsrs_card)).to_dict() == snapshot.fsrs_card
    assert (
        Scheduler.from_json(json.dumps(snapshot.scheduler_parameters)).to_dict()
        == snapshot.scheduler_parameters
    )


@pytest.mark.parametrize("case", FIXTURE["initial"], ids=lambda case: case["rating"])
def test_all_first_ratings_match_pinned_native_fixture(case: dict) -> None:
    assert version("fsrs") == "6.3.4"
    with patch("app.infrastructure.scheduler.fsrs_adapter.uuid4", return_value=UUID(int=42)):
        snapshot = PyFsrsScheduler().review(None, Rating(case["rating"]), NOW)
    assert_snapshot(snapshot, case)


def test_fixed_history_survives_restart_and_does_not_mutate_inputs() -> None:
    previous = None
    with patch("app.infrastructure.scheduler.fsrs_adapter.uuid4", return_value=UUID(int=42)):
        for case in FIXTURE["history"]:
            saved = deepcopy(previous)
            current = PyFsrsScheduler().review(
                previous, Rating(case["rating"]), datetime.fromisoformat(case["reviewed_at"])
            )
            assert previous == saved
            assert_snapshot(current, case)
            previous = current


@pytest.mark.parametrize(
    "instant",
    [
        NOW,
        NOW.astimezone(timezone(timedelta(hours=2))),
        NOW.astimezone(timezone(timedelta(hours=-5))),
    ],
)
def test_offsets_are_the_same_utc_instant(instant: datetime) -> None:
    with patch("app.infrastructure.scheduler.fsrs_adapter.uuid4", return_value=UUID(int=42)):
        assert_snapshot(PyFsrsScheduler().review(None, Rating.GOOD, instant), FIXTURE["initial"][2])


@pytest.mark.parametrize("seconds", [0, 599.999999, 600, 600.000001, 86400])
def test_same_time_due_and_day_boundaries_match_upstream(seconds: float) -> None:
    adapter = PyFsrsScheduler()
    previous = adapter.review(None, Rating.GOOD, NOW)
    instant = NOW + timedelta(seconds=seconds)
    from fsrs import Rating as FsrsRating

    expected, _ = Scheduler(enable_fuzzing=False).review_card(
        Card.from_json(json.dumps(previous.fsrs_card)), FsrsRating.Good, review_datetime=instant
    )
    result = adapter.review(previous, Rating.GOOD, instant)
    assert result.fsrs_card == expected.to_dict()
    assert result.due_at > instant


def test_naive_and_backwards_clock_are_rejected() -> None:
    adapter = PyFsrsScheduler()
    with pytest.raises(ValueError, match="aware"):
        adapter.review(None, Rating.GOOD, NOW.replace(tzinfo=None))
    previous = adapter.review(None, Rating.GOOD, NOW)
    with pytest.raises(ValueError, match="precedes"):
        adapter.review(previous, Rating.GOOD, NOW - timedelta(microseconds=1))


@pytest.mark.parametrize(
    "change",
    [
        {"scheduler_version": "fsrs-unknown"},
        {"serialization_version": 2},
        {"scheduler_parameters": {}},
        {"due_at": NOW + timedelta(days=1)},
        {"last_reviewed_at": None},
    ],
)
def test_incompatible_snapshot_is_never_silently_reset(change: dict) -> None:
    adapter = PyFsrsScheduler()
    previous = adapter.review(None, Rating.GOOD, NOW)
    with pytest.raises(ValueError):
        adapter.review(replace(previous, **change), Rating.GOOD, NOW)


@pytest.mark.parametrize(
    "change",
    [
        {"state": 99},
        {"step": 99},
        {"step": None},
        {"stability": None},
        {"stability": -1},
        {"difficulty": float("nan")},
        {"difficulty": 11},
        {"due": "2026-12-27T12:10:00"},
        {"last_review": None},
        {"card_id": "42"},
        {"unknown": True},
        {"state": 2, "step": 0},
    ],
)
def test_corrupt_card_fails_without_invoking_review(change: dict) -> None:
    adapter = PyFsrsScheduler()
    previous = adapter.review(None, Rating.GOOD, NOW)
    changed = replace(previous, fsrs_card={**previous.fsrs_card, **change})
    with (
        patch.object(Scheduler, "review_card", side_effect=AssertionError("must not run")),
        pytest.raises(ValueError),
    ):
        adapter.review(changed, Rating.GOOD, NOW)


def test_returned_json_does_not_change_adapter_policy() -> None:
    adapter = PyFsrsScheduler()
    first = adapter.review(None, Rating.GOOD, NOW)
    first.scheduler_parameters["enable_fuzzing"] = True
    second = adapter.review(None, Rating.GOOD, NOW)
    assert second.scheduler_parameters == FIXTURE["scheduler_parameters"]
