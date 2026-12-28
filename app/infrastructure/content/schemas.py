"""Validate decoded content data without I/O.

These are file-boundary schemas, not domain entities or HTTP DTOs. They check
individual records and taxonomy-file uniqueness; cross-file resolution, Markdown
syntax, and publication history belong to later validation/editorial steps.
See docs/content-format.md for the complete format and enforcement boundaries.
"""

import re
from collections.abc import Iterable
from datetime import date
from enum import StrEnum
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

ContentId = Annotated[
    str,
    StringConstraints(strict=True, max_length=128, pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$"),
]
NonBlankText = Annotated[str, StringConstraints(strict=True, min_length=1, pattern=r"\S")]
PositiveInteger = Annotated[int, Field(strict=True, ge=1)]


def _require_unique(values: Iterable[str], label: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"Duplicate {label}: {value}")
        seen.add(value)


def _unique_ids(values: list[str]) -> list[str]:
    _require_unique(values, "identifier")
    return values


UniqueIds = Annotated[list[ContentId], AfterValidator(_unique_ids)]


def _date_only(value: object) -> object:
    # YAML loaders may decode an unquoted date. Do not coerce timestamps or epochs.
    if type(value) is date:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value
    raise ValueError("Expected a calendar date in YYYY-MM-DD format")


VerificationDate = Annotated[date, BeforeValidator(_date_only)]


class ContentSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)


class Difficulty(StrEnum):
    JUNIOR = "junior"
    MIDDLE = "middle"
    SENIOR = "senior"


class Priority(StrEnum):
    CORE = "core"
    IMPORTANT = "important"
    OPTIONAL = "optional"


class PublicationStatus(StrEnum):
    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class SectionName(StrEnum):
    QUICK_ANSWER = "Quick Answer"
    STANDARD_ANSWER = "Standard Answer"
    DEEP_DIVE = "Deep Dive"
    CODE_EXAMPLES = "Code Examples"
    SENIOR_NOTES = "Senior Notes"
    PITFALLS = "Pitfalls"


class TaxonomyEntry(ContentSchema):
    id: ContentId
    slug: ContentId
    title: NonBlankText
    description: NonBlankText | None = None


class TrackTopic(ContentSchema):
    topic_id: ContentId
    weight: PositiveInteger


class Track(TaxonomyEntry):
    topics: list[TrackTopic]

    @field_validator("topics")
    @classmethod
    def unique_topics(cls, topics: list[TrackTopic]) -> list[TrackTopic]:
        _require_unique((topic.topic_id for topic in topics), "track topic_id")
        return topics


class Topic(TaxonomyEntry):
    pass


class Concept(TaxonomyEntry):
    topic_id: ContentId
    prerequisites: UniqueIds = Field(default_factory=list)

    @model_validator(mode="after")
    def no_self_prerequisite(self) -> Self:
        if self.id in self.prerequisites:
            raise ValueError("A concept cannot be its own prerequisite")
        return self


def _unique_entries(entries: Iterable[TaxonomyEntry]) -> None:
    entries = list(entries)
    _require_unique((entry.id for entry in entries), "id")
    _require_unique((entry.slug for entry in entries), "slug")


class TracksFile(ContentSchema):
    tracks: list[Track]

    @field_validator("tracks")
    @classmethod
    def unique_entries(cls, entries: list[Track]) -> list[Track]:
        _unique_entries(entries)
        return entries


class TopicsFile(ContentSchema):
    topics: list[Topic]

    @field_validator("topics")
    @classmethod
    def unique_entries(cls, entries: list[Topic]) -> list[Topic]:
        _unique_entries(entries)
        return entries


class ConceptsFile(ContentSchema):
    concepts: list[Concept]

    @field_validator("concepts")
    @classmethod
    def unique_entries(cls, entries: list[Concept]) -> list[Concept]:
        _unique_entries(entries)
        return entries


class QuestionAlias(ContentSchema):
    from_id: ContentId
    to_id: ContentId

    @model_validator(mode="after")
    def different_target(self) -> Self:
        if self.from_id == self.to_id:
            raise ValueError("An alias cannot target itself")
        return self


class AliasesFile(ContentSchema):
    aliases: list[QuestionAlias]

    @field_validator("aliases")
    @classmethod
    def unique_sources(cls, aliases: list[QuestionAlias]) -> list[QuestionAlias]:
        _require_unique((alias.from_id for alias in aliases), "alias from_id")
        return aliases


class SourceReference(ContentSchema):
    title: NonBlankText
    url: HttpUrl

    @field_validator("url", mode="before")
    @classmethod
    def absolute_url(cls, value: object) -> object:
        if isinstance(value, str):
            if any(character.isspace() for character in value) or "\\" in value:
                raise ValueError("Source URLs cannot contain whitespace or backslashes")
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("Source URLs must be absolute HTTP(S) URLs with a host")
        return value

    @field_validator("url")
    @classmethod
    def no_credentials(cls, url: HttpUrl) -> HttpUrl:
        if url.username is not None or url.password is not None:
            raise ValueError("Source URLs cannot contain credentials")
        return url


class QuestionFrontmatter(ContentSchema):
    id: ContentId
    slug: ContentId
    title: NonBlankText
    topic_id: ContentId
    concept_id: ContentId
    difficulty: Difficulty
    priority: Priority
    estimated_minutes: PositiveInteger
    status: PublicationStatus
    content_revision: PositiveInteger
    tags: UniqueIds = Field(default_factory=list)
    prerequisites: UniqueIds = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list)
    technology_version: NonBlankText | None = None
    last_verified_at: VerificationDate | None = None
    previously_difficult: StrictBool = False

    @model_validator(mode="after")
    def no_self_prerequisite(self) -> Self:
        if self.id in self.prerequisites:
            raise ValueError("A question cannot be its own prerequisite")
        return self


class QuestionCard(ContentSchema):
    """Check already separated sections; never parse or sanitize Markdown here.

    ValidationError rejects unknown/blank sections or a published card without both
    answers. Nonpublished cards may omit sections. Validation is pure and does not
    prove human approval, link reachability, or safety of the raw Markdown syntax.
    """

    frontmatter: QuestionFrontmatter
    sections: dict[SectionName, NonBlankText] = Field(default_factory=dict)

    @model_validator(mode="after")
    def published_answers(self) -> Self:
        if self.frontmatter.status == PublicationStatus.PUBLISHED:
            for section in (SectionName.QUICK_ANSWER, SectionName.STANDARD_ANSWER):
                if section not in self.sections:
                    raise ValueError(f"Published cards require {section}")
        return self
