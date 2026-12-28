"""Composition root: wire HTTP infrastructure and the startup content snapshot."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware

from app.api.errors import (
    SafeErrorMiddleware,
    catalog_not_found_handler,
    http_error_handler,
    profile_unavailable_handler,
    review_conflict_handler,
    validation_error_handler,
)
from app.api.health import router as health_router
from app.api.middleware import RequestContextMiddleware
from app.api.schemas.errors import ErrorResponse
from app.api.v1 import questions, reviews, statistics, topics, tracks
from app.application.content.catalog import CatalogNotFound, CatalogQueries
from app.application.statistics.get_overview import GetStatisticsOverview
from app.application.study.grade_review import GradeReview, ProfileUnavailable, ReviewConflict
from app.application.study.list_due_reviews import ListDueReviews
from app.core.config import Settings
from app.core.version import API_VERSION
from app.infrastructure.content.content_index import build_content_index
from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.file_repository import FileContentRepository
from app.infrastructure.db.session import Database
from app.infrastructure.scheduler.fsrs_adapter import PyFsrsScheduler


def build_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            index = build_content_index(settings.content_dir)
        except ContentValidationError:
            logging.getLogger("interview_hub").error(
                "content_invalid", extra={"error_code": "content_invalid"}
            )
            # CLI lint provides local diagnostics; server logs must not expose
            # file paths, source text or underlying parser exceptions.
            raise RuntimeError("content_invalid") from None
        app.state.content_repository = FileContentRepository(index)
        app.state.catalog = CatalogQueries(app.state.content_repository)
        database = Database(settings.database_url.get_secret_value())
        app.state.study_uow_factory = database
        try:
            app.state.grade_review = GradeReview(
                app.state.content_repository, database, PyFsrsScheduler()
            )
            app.state.due_reviews = ListDueReviews(app.state.content_repository, database)
            app.state.statistics_overview = GetStatisticsOverview(
                app.state.content_repository, database
            )
            yield
        finally:
            await database.dispose()
            del app.state.study_uow_factory
            del app.state.grade_review
            del app.state.due_reviews
            del app.state.statistics_overview
            del app.state.catalog
            del app.state.content_repository

    app = FastAPI(
        title="Interview Hub Backend", version=API_VERSION, debug=False, lifespan=lifespan
    )
    app.include_router(health_router)
    catalog_router = APIRouter(
        prefix="/api/v1",
        responses={
            422: {"model": ErrorResponse, "description": "Invalid path or query parameters."},
            500: {"model": ErrorResponse, "description": "Internal server error."},
        },
    )
    for router in (
        tracks.router,
        topics.router,
        questions.router,
        reviews.router,
        statistics.router,
    ):
        catalog_router.include_router(router)
    app.include_router(catalog_router)
    app.add_exception_handler(CatalogNotFound, catalog_not_found_handler)
    app.add_exception_handler(ReviewConflict, review_conflict_handler)
    app.add_exception_handler(ProfileUnavailable, profile_unavailable_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)

    # Last added is outermost: IDs cover preflights; CORS covers handled 500s.
    app.add_middleware(SafeErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    return app
