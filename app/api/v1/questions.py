"""Question catalog transport; answer reveal is frontend state."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogDependency
from app.api.schemas.catalog import (
    CatalogId,
    QuestionPage,
    QuestionResponse,
    QuestionsQuery,
    QuestionSummary,
)
from app.api.schemas.errors import ErrorResponse

router = APIRouter()


@router.get(
    "/questions", response_model=QuestionPage, operation_id="listQuestions", tags=["questions"]
)
async def list_questions(
    catalog: CatalogDependency, query: Annotated[QuestionsQuery, Query()]
) -> QuestionPage:
    """Intersect filters before pagination, sorted by ID. Only published summaries are returned."""
    page = catalog.list_questions(
        query.pagination(),
        topic=query.topic,
        difficulty=query.difficulty,
        priority=query.priority,
    )
    return QuestionPage(
        items=[QuestionSummary.model_validate(question) for question in page.items],
        total=page.total,
        offset=page.offset,
        limit=page.limit,
    )


@router.get(
    "/questions/{id}",
    response_model=QuestionResponse,
    operation_id="getQuestion",
    tags=["questions"],
    responses={404: {"model": ErrorResponse, "description": "Unknown or unpublished question."}},
)
async def get_question(id: CatalogId, catalog: CatalogDependency) -> QuestionResponse:
    """Get inert Markdown and metadata. Direct aliases return the canonical published ID (200)."""
    return QuestionResponse.from_question(catalog.get_question(id))
