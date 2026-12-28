"""Topic catalog transport."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogDependency
from app.api.schemas.catalog import (
    CatalogId,
    ConceptResponse,
    TopicDetailResponse,
    TopicPage,
    TopicResponse,
    TopicsQuery,
)
from app.api.schemas.errors import ErrorResponse

router = APIRouter()


@router.get("/topics", response_model=TopicPage, operation_id="listTopics", tags=["topics"])
async def list_topics(
    catalog: CatalogDependency, query: Annotated[TopicsQuery, Query()]
) -> TopicPage:
    """Intersect track/priority filters, sort by ID and paginate. Unknown tracks yield no items."""
    page = catalog.list_topics(query.pagination(), track=query.track, priority=query.priority)
    return TopicPage(
        items=[TopicResponse.model_validate(topic) for topic in page.items],
        total=page.total,
        offset=page.offset,
        limit=page.limit,
    )


@router.get(
    "/topics/{slug}",
    response_model=TopicDetailResponse,
    operation_id="getTopic",
    tags=["topics"],
    responses={404: {"model": ErrorResponse, "description": "Unknown topic slug."}},
)
async def get_topic(slug: CatalogId, catalog: CatalogDependency) -> TopicDetailResponse:
    """Get a topic by slug and its concepts sorted by ID; taxonomy may have no published cards."""
    details = catalog.get_topic(slug)
    return TopicDetailResponse(
        **TopicResponse.model_validate(details.topic).model_dump(),
        concepts=[ConceptResponse.model_validate(concept) for concept in details.concepts],
    )
