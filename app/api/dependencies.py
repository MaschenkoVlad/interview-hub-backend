"""Transport dependency access; concrete wiring stays in composition.py."""

from typing import Annotated, cast

from fastapi import Depends, Request

from app.application.content.catalog import CatalogQueries
from app.application.statistics.get_overview import GetStatisticsOverview
from app.application.study.grade_review import GradeReview
from app.application.study.list_due_reviews import ListDueReviews


def get_catalog(request: Request) -> CatalogQueries:
    return cast(CatalogQueries, request.app.state.catalog)


CatalogDependency = Annotated[CatalogQueries, Depends(get_catalog)]


def get_grade_review(request: Request) -> GradeReview:
    return cast(GradeReview, request.app.state.grade_review)


GradeReviewDependency = Annotated[GradeReview, Depends(get_grade_review)]


def get_due_reviews(request: Request) -> ListDueReviews:
    return cast(ListDueReviews, request.app.state.due_reviews)


DueReviewsDependency = Annotated[ListDueReviews, Depends(get_due_reviews)]


def get_statistics_overview(request: Request) -> GetStatisticsOverview:
    return cast(GetStatisticsOverview, request.app.state.statistics_overview)


StatisticsOverviewDependency = Annotated[GetStatisticsOverview, Depends(get_statistics_overview)]
