"""Recall counts and catalog coverage, never quiz scores or estimated mastery."""

from pydantic import ConfigDict, Field

from app.api.schemas.errors import ApiModel


class OverviewQuery(ApiModel):
    """No filters in B-08; reject unknown query keys like other catalog reads."""


class StatisticsModel(ApiModel):
    model_config = ConfigDict(from_attributes=True)


class RatingDistributionResponse(StatisticsModel):
    again: int = Field(ge=0)
    hard: int = Field(ge=0)
    good: int = Field(ge=0)
    easy: int = Field(ge=0)


class CoverageResponse(StatisticsModel):
    reviewed_questions: int = Field(
        ge=0, description="Distinct reviewed IDs still present in the published catalog."
    )
    published_questions: int = Field(ge=0, description="Current published catalog size.")
    ratio: float | None = Field(
        ge=0, le=1, description="Reviewed / published; null when the catalog is empty."
    )


class StatisticsOverviewResponse(StatisticsModel):
    total_attempts: int = Field(ge=0, description="All saved local-profile review events.")
    rating_distribution: RatingDistributionResponse
    coverage: CoverageResponse
    due_count: int = Field(ge=0, description="Published states due at or before server time.")
