"""Versioned event-snapshot envelope, independent of the opaque FSRS card schema."""

from dataclasses import asdict
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.domain.study.entities import JsonObject, SchedulerSnapshot


class StoredSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, hide_input_in_errors=True)

    snapshot_version: Literal[1]
    fsrs_card: JsonObject
    scheduler_version: str = Field(min_length=1, max_length=64)
    serialization_version: int = Field(gt=0)
    scheduler_parameters: JsonObject
    due_at: AwareDatetime
    last_reviewed_at: AwareDatetime | None


def encode_snapshot(snapshot: SchedulerSnapshot) -> JsonObject:
    """Detach JSON values and retain all version/parameter/timestamp metadata."""
    return StoredSnapshot.model_validate({"snapshot_version": 1, **asdict(snapshot)}).model_dump(
        mode="json"
    )


def decode_snapshot(value: JsonObject) -> SchedulerSnapshot:
    """Reject unsupported envelopes rather than silently interpreting old state."""
    stored = StoredSnapshot.model_validate(value)
    return SchedulerSnapshot(
        fsrs_card=stored.fsrs_card,
        scheduler_version=stored.scheduler_version,
        serialization_version=stored.serialization_version,
        scheduler_parameters=stored.scheduler_parameters,
        due_at=stored.due_at,
        last_reviewed_at=stored.last_reviewed_at,
    )
