"""Normalize transport errors and contain unexpected failures before CORS."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.schemas.errors import ErrorDetail, ErrorResponse, ValidationIssue
from app.application.content.catalog import CatalogNotFound
from app.application.study.grade_review import ProfileUnavailable, ReviewConflict


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[ValidationIssue] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    request.state.error_code = code
    body = ErrorResponse(
        error=ErrorDetail(code=code, message=message, details=details),
        request_id=request.state.request_id,
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json", by_alias=True),
        headers=headers,
    )


async def http_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    codes = {404: "not_found", 405: "method_not_allowed"}
    try:
        message = HTTPStatus(exc.status_code).phrase
    except ValueError:
        message = "Request failed"
    return error_response(
        request,
        exc.status_code,
        codes.get(exc.status_code, "http_error"),
        message,
        headers=exc.headers,
    )


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Even an unknown property name is submitted data, not trusted schema metadata.
    # Keep declared field locations useful without echoing arbitrary extra keys.
    details = [
        ValidationIssue(
            location=[*error["loc"][:-1], "<extra>"]
            if error["type"] == "extra_forbidden"
            else list(error["loc"]),
            type=error["type"],
        )
        for error in exc.errors()
    ]
    return error_response(request, 422, "validation_error", "Request validation failed", details)


async def catalog_not_found_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, CatalogNotFound)
    return error_response(request, 404, "not_found", "Not Found")


async def review_conflict_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ReviewConflict)
    return error_response(
        request, 409, "review_request_conflict", "Request ID was already used for another grade"
    )


async def profile_unavailable_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ProfileUnavailable)
    return error_response(request, 503, "profile_unavailable", "Local study profile is unavailable")


class SafeErrorMiddleware:
    """Return generic 500s inside CORS; do not log exception text or request bodies."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":

            async def safe_startup_send(message: Message) -> None:
                # Starlette puts a traceback in startup.failed. Keep parser paths
                # and internals out of server logs; local CLI lint has diagnostics.
                if message["type"] == "lifespan.startup.failed":
                    await send(
                        {
                            "type": "lifespan.startup.failed",
                            "message": "Application startup failed.",
                        }
                    )
                else:
                    await send(message)

            await self.app(scope, receive, safe_startup_send)
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def track_start(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_start)
        except Exception:
            # A started response cannot be replaced (e.g. a future streaming response).
            if response_started:
                raise
            response = error_response(
                Request(scope), 500, "internal_error", "Internal server error"
            )
            await response(scope, receive, send)
