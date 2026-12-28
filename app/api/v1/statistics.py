"""Read-only statistics transport."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import StatisticsOverviewDependency
from app.api.schemas.errors import ErrorResponse
from app.api.schemas.statistics import OverviewQuery, StatisticsOverviewResponse

router = APIRouter()


@router.get(
    "/statistics/overview",
    response_model=StatisticsOverviewResponse,
    operation_id="getStatisticsOverview",
    tags=["statistics"],
    responses={
        503: {
            "model": ErrorResponse,
            "description": "Local study profile has not been initialized.",
        },
    },
)
async def get_statistics_overview(
    statistics: StatisticsOverviewDependency, query: Annotated[OverviewQuery, Query()]
) -> StatisticsOverviewResponse:
    """All-time saved attempts/ratings, current published coverage and due count.

    Coverage is a fraction, null for an empty catalog; it does not measure mastery.
    Historical retired attempts remain counted without merging replacement IDs.
    """
    return StatisticsOverviewResponse.model_validate(await statistics.execute())
