"""Track catalog transport."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogDependency
from app.api.schemas.catalog import PageQuery, TrackPage, TrackResponse

router = APIRouter()


@router.get("/tracks", response_model=TrackPage, operation_id="listTracks", tags=["tracks"])
async def list_tracks(
    catalog: CatalogDependency, query: Annotated[PageQuery, Query()]
) -> TrackPage:
    """List tracks in ascending ID order, including tracks without published questions."""
    page = catalog.list_tracks(query.pagination())
    return TrackPage(
        items=[TrackResponse.model_validate(track) for track in page.items],
        total=page.total,
        offset=page.offset,
        limit=page.limit,
    )
