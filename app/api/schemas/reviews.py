"""B-07 recall grading wire contract; no scheduler or persistence details."""

from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field

from app.api.schemas.catalog import CatalogId, CatalogModel, PageResponse, QuestionSummary
from app.api.schemas.errors import ApiModel
from app.domain.study.entities import Rating


class GradeReviewRequest(ApiModel):
    model_config = ConfigDict(
        populate_by_name=False, validate_by_name=False, validate_by_alias=True
    )

    question_id: CatalogId
    rating: Rating
    request_id: UUID = Field(
        description="Client-generated idempotency UUID. Reuse the same payload for retries."
    )


class GradeReviewResponse(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: CatalogId
    rating: Rating
    reviewed_at: AwareDatetime
    next_due_at: AwareDatetime
    review_event_id: UUID


class DueReviewResponse(CatalogModel):
    question: QuestionSummary
    due_at: AwareDatetime


class DueReviewPage(PageResponse[DueReviewResponse]):
    pass
