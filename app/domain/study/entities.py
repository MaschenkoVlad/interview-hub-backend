"""Persisted learning facts; no scheduling algorithm or transport schemas."""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]

LOCAL_PROFILE_ID = UUID("00000000-0000-0000-0000-000000000001")


def as_utc(value: datetime) -> datetime:
    """Normalize an aware instant; reject ambiguous naive timestamps."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An aware timestamp is required")
    return value.astimezone(UTC)


class Rating(StrEnum):
    AGAIN = "again"
    HARD = "hard"
    GOOD = "good"
    EASY = "easy"


@dataclass(frozen=True, slots=True)
class StudyProfile:
    id: UUID
    display_name: str
    timezone: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class SchedulerSnapshot:
    """Opaque serialized card plus the metadata needed to interpret it later.

    Storage treats these values as opaque; the scheduler adapter owns
    card/parameter validation and version compatibility. JSON
    objects are caller-owned; repositories detach them when reading/writing.
    """

    fsrs_card: JsonObject
    scheduler_version: str
    serialization_version: int
    scheduler_parameters: JsonObject
    due_at: datetime
    last_reviewed_at: datetime | None

    def __post_init__(self) -> None:
        if self.serialization_version < 1 or not self.scheduler_version.strip():
            raise ValueError("Scheduler metadata must be versioned")
        object.__setattr__(self, "due_at", as_utc(self.due_at))
        if self.last_reviewed_at is not None:
            object.__setattr__(self, "last_reviewed_at", as_utc(self.last_reviewed_at))


@dataclass(frozen=True, slots=True)
class ReviewState:
    profile_id: UUID
    question_id: str
    snapshot: SchedulerSnapshot
    updated_at: datetime
    version: int


@dataclass(frozen=True, slots=True)
class ReviewEvent:
    id: UUID
    profile_id: UUID
    question_id: str
    request_id: UUID
    rating: Rating
    reviewed_at: datetime
    content_revision: int
    state_before: SchedulerSnapshot | None
    state_after: SchedulerSnapshot
