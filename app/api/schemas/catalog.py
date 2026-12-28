"""Frozen v0.2.0 catalog wire shapes, separate from file validation schemas."""

from datetime import date
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, HttpUrl, StringConstraints

from app.api.schemas.errors import ApiModel
from app.application.content.catalog import DEFAULT_LIMIT, MAX_LIMIT, Pagination
from app.domain.content.entities import Question

CatalogId = Annotated[
    str, StringConstraints(max_length=128, pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
]
Difficulty = Literal["junior", "middle", "senior"]
Priority = Literal["core", "important", "optional"]


class PageQuery(ApiModel):
    offset: int = Field(default=0, ge=0, description="Skip this many filtered items.")
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Maximum page size.")

    def pagination(self) -> Pagination:
        return Pagination(self.offset, self.limit)


class TopicsQuery(PageQuery):
    track: CatalogId | None = Field(default=None, description="Exact track ID, not slug.")
    priority: Priority | None = Field(
        default=None, description="Topics with a published question of this priority."
    )


class QuestionsQuery(PageQuery):
    topic: CatalogId | None = Field(default=None, description="Exact topic ID, not slug.")
    difficulty: Difficulty | None = None
    priority: Priority | None = None


class CatalogModel(ApiModel):
    model_config = ConfigDict(from_attributes=True)


class TrackTopicResponse(CatalogModel):
    topic_id: CatalogId
    weight: int = Field(ge=1)


class TrackResponse(CatalogModel):
    id: CatalogId
    slug: CatalogId
    title: str
    description: str | None
    topics: list[TrackTopicResponse]


class TopicResponse(CatalogModel):
    id: CatalogId
    slug: CatalogId
    title: str
    description: str | None


class ConceptResponse(TopicResponse):
    topic_id: CatalogId
    prerequisites: list[CatalogId]


class TopicDetailResponse(TopicResponse):
    concepts: list[ConceptResponse]


class QuestionSummary(CatalogModel):
    id: CatalogId
    slug: CatalogId
    title: str
    topic_id: CatalogId
    concept_id: CatalogId
    difficulty: Difficulty
    priority: Priority
    estimated_minutes: int = Field(ge=1)
    content_revision: int = Field(ge=1)


class AnswerResponse(ApiModel):
    """Inert Markdown; absent optional sections are explicit nulls."""

    quick: str
    standard: str
    deep_dive: str | None
    code_examples: str | None
    senior_notes: str | None
    pitfalls: str | None


class SourceLinkResponse(CatalogModel):
    title: str
    url: HttpUrl


class QuestionResponse(QuestionSummary):
    answer: AnswerResponse
    tags: list[str]
    prerequisites: list[CatalogId]
    source_links: list[SourceLinkResponse]
    technology_version: str | None
    last_verified_at: date | None = Field(
        description="Editorial date (YYYY-MM-DD), not a timestamp."
    )
    previously_difficult: bool

    @classmethod
    def from_question(cls, question: Question) -> "QuestionResponse":
        return cls(
            **QuestionSummary.model_validate(question).model_dump(),
            answer=AnswerResponse(
                quick=question.sections["Quick Answer"],
                standard=question.sections["Standard Answer"],
                deep_dive=question.sections.get("Deep Dive"),
                code_examples=question.sections.get("Code Examples"),
                senior_notes=question.sections.get("Senior Notes"),
                pitfalls=question.sections.get("Pitfalls"),
            ),
            tags=list(question.tags),
            prerequisites=list(question.prerequisites),
            source_links=[
                SourceLinkResponse.model_validate(source) for source in question.source_references
            ],
            technology_version=question.technology_version,
            last_verified_at=question.last_verified_at,
            previously_difficult=question.previously_difficult,
        )


class PageResponse[T](ApiModel):
    items: list[T]
    total: int = Field(ge=0, description="Matching items before pagination.")
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=MAX_LIMIT)


class TrackPage(PageResponse[TrackResponse]):
    pass


class TopicPage(PageResponse[TopicResponse]):
    pass


class QuestionPage(PageResponse[QuestionSummary]):
    pass
