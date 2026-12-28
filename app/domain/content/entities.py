"""Immutable catalog values; validated by the adapter before entering the domain."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Topic:
    id: str
    slug: str
    title: str
    description: str | None


@dataclass(frozen=True, slots=True)
class TrackTopic:
    topic_id: str
    weight: int


@dataclass(frozen=True, slots=True)
class Track:
    id: str
    slug: str
    title: str
    description: str | None
    topics: tuple[TrackTopic, ...]


@dataclass(frozen=True, slots=True)
class Concept:
    id: str
    slug: str
    title: str
    description: str | None
    topic_id: str
    prerequisites: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SourceReference:
    title: str
    url: str


@dataclass(frozen=True, slots=True)
class Question:
    """A published card. Prerequisites contain resolved canonical question IDs."""

    id: str
    slug: str
    title: str
    topic_id: str
    concept_id: str
    difficulty: str
    priority: str
    estimated_minutes: int
    content_revision: int
    tags: tuple[str, ...]
    prerequisites: tuple[str, ...]
    source_references: tuple[SourceReference, ...]
    technology_version: str | None
    last_verified_at: date | None
    previously_difficult: bool
    sections: Mapping[str, str]

    def __post_init__(self) -> None:
        # Copy before freezing so a caller cannot mutate the backing dictionary.
        object.__setattr__(self, "sections", MappingProxyType(dict(self.sections)))
