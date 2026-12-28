"""Recall grading transport; the application owns all state changes."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import DueReviewsDependency, GradeReviewDependency
from app.api.schemas.catalog import PageQuery
from app.api.schemas.errors import ErrorResponse
from app.api.schemas.reviews import (
    DueReviewPage,
    DueReviewResponse,
    GradeReviewRequest,
    GradeReviewResponse,
)
from app.application.study.grade_review import GradeReviewCommand

router = APIRouter()


@router.get(
    "/reviews/due",
    response_model=DueReviewPage,
    operation_id="listDueReviews",
    tags=["reviews"],
    responses={
        503: {
            "model": ErrorResponse,
            "description": "Local study profile has not been initialized.",
        },
    },
)
async def list_due_reviews(
    reviews: DueReviewsDependency, query: Annotated[PageQuery, Query()]
) -> DueReviewPage:
    """Published states due at or before now, ordered by dueAt then question ID.

    New cards and historical retired IDs are excluded. No state is created.
    """
    page = await reviews.execute(query.pagination())
    return DueReviewPage(
        items=[DueReviewResponse.model_validate(item) for item in page.items],
        total=page.total,
        offset=page.offset,
        limit=page.limit,
    )


@router.post(
    "/reviews/grade",
    response_model=GradeReviewResponse,
    operation_id="gradeReview",
    tags=["reviews"],
    responses={
        404: {"model": ErrorResponse, "description": "Unknown or unpublished question."},
        409: {
            "model": ErrorResponse,
            "description": "Request UUID reused with a different payload.",
        },
        422: {"model": ErrorResponse, "description": "Invalid grade request body."},
        503: {
            "model": ErrorResponse,
            "description": "Local study profile has not been initialized.",
        },
    },
)
async def grade_review(
    body: GradeReviewRequest, grading: GradeReviewDependency
) -> GradeReviewResponse:
    """Commit one recall grade. Identical retries return the originally persisted result.

    IDs/aliases resolve to the canonical published question before grading.
    requestId in the body is independent of the X-Request-ID correlation header.
    """
    result = await grading.execute(
        GradeReviewCommand(body.question_id, body.rating, body.request_id)
    )
    return GradeReviewResponse.model_validate(result)
