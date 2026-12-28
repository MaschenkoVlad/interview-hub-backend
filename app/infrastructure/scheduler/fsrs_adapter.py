"""Pinned Py-FSRS serialization and deterministic MVP policy (ADR-BE-004)."""

import json
from datetime import datetime
from typing import cast
from uuid import uuid4

from fsrs import Card, Scheduler, State
from fsrs import Rating as FsrsRating
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.domain.study.entities import JsonObject, Rating, SchedulerSnapshot, as_utc

SCHEDULER_VERSION = "fsrs-6.3.4"
SERIALIZATION_VERSION = 1
RATINGS = {
    Rating.AGAIN: FsrsRating.Again,
    Rating.HARD: FsrsRating.Hard,
    Rating.GOOD: FsrsRating.Good,
    Rating.EASY: FsrsRating.Easy,
}


class StoredCard(BaseModel):
    """Validate persisted reviewed cards before upstream's permissive decoder."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    card_id: int = Field(ge=0)
    state: int = Field(ge=1, le=3)
    step: int | None = Field(ge=0)
    stability: float = Field(gt=0)
    difficulty: float = Field(ge=1, le=10)
    due: AwareDatetime
    last_review: AwareDatetime


class PyFsrsScheduler:
    def __init__(self) -> None:
        # Preserve pinned upstream defaults, except random interval fuzzing.
        # Full settings are persisted; no implicit policy changes on resume.
        self._scheduler = Scheduler(enable_fuzzing=False)
        self._parameters: JsonObject = json.loads(self._scheduler.to_json())

    def review(
        self, previous: SchedulerSnapshot | None, rating: Rating, reviewed_at: datetime
    ) -> SchedulerSnapshot:
        """Run exactly one upstream transition at an explicit aware UTC instant.

        Return detached native Card/settings JSON and version metadata. Reject
        incompatible settings/versions, corrupt cards and backwards clocks rather
        than resetting learning history. No I/O, persistence or custom FSRS math.
        """
        instant = as_utc(reviewed_at)
        if previous is None:
            card = Card(card_id=uuid4().int, due=instant)
        else:
            card = self._restore(previous)
            if card.last_review is not None and instant < card.last_review:
                raise ValueError("Review time precedes the previous review")

        card, _ = self._scheduler.review_card(card, RATINGS[rating], review_datetime=instant)
        return SchedulerSnapshot(
            fsrs_card=cast(JsonObject, json.loads(card.to_json())),
            scheduler_version=SCHEDULER_VERSION,
            serialization_version=SERIALIZATION_VERSION,
            scheduler_parameters=cast(JsonObject, json.loads(self._scheduler.to_json())),
            due_at=card.due,
            last_reviewed_at=card.last_review,
        )

    def _restore(self, previous: SchedulerSnapshot) -> Card:
        if (
            previous.scheduler_version != SCHEDULER_VERSION
            or previous.serialization_version != SERIALIZATION_VERSION
            or previous.scheduler_parameters != self._parameters
        ):
            raise ValueError("Unsupported scheduler snapshot policy")
        encoded = json.dumps(previous.fsrs_card, allow_nan=False)
        stored = StoredCard.model_validate_json(encoded)
        if (
            stored.due != previous.due_at
            or stored.last_review != previous.last_reviewed_at
            or stored.due <= stored.last_review
        ):
            raise ValueError("Inconsistent scheduler timestamps")
        # Check before Card.from_json: its constructor defaults a missing learning
        # step to zero, which would silently repair/reset corrupt persisted state.
        if stored.state == State.Review:
            if stored.step is not None:
                raise ValueError("Review card cannot have a learning step")
        else:
            steps = (
                self._scheduler.learning_steps
                if stored.state == State.Learning
                else self._scheduler.relearning_steps
            )
            if stored.step is None or stored.step >= len(steps):
                raise ValueError("Invalid learning step")
        card = Card.from_json(encoded)
        card.due = as_utc(card.due)
        card.last_review = as_utc(stored.last_review)
        return card
