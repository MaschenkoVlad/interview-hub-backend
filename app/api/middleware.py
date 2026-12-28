"""Correlation IDs and one privacy-preserving completion log per HTTP request."""

import logging
from time import perf_counter
from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("interview_hub.requests")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        values = Headers(scope=scope).getlist("x-request-id")
        try:
            request_id = UUID(values[0]) if len(values) == 1 else uuid4()
        except ValueError:
            request_id = uuid4()
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        started = perf_counter()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = str(request_id)
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            logger.log(
                logging.ERROR if status_code >= 500 else logging.INFO,
                "http_request",
                extra={
                    "request_id": str(request_id),
                    "method": scope["method"],
                    # Route templates are safe; raw paths/query strings may contain secrets.
                    "route": getattr(scope.get("route"), "path", None),
                    "status_code": status_code,
                    "duration_ms": round((perf_counter() - started) * 1000, 3),
                    "error_code": state.get("error_code"),
                },
            )
