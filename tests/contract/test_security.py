"""Privacy and local browser boundaries across the real HTTP middleware stack."""

import json
import logging
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_grade_review
from app.application.study.grade_review import GradeReview
from app.core.logging import JsonFormatter

PRIVATE = "private-person@example.invalid:/private/operator/secret"


@pytest.mark.parametrize("transport", ["query", "body"])
def test_unknown_field_names_cannot_leak_private_text(
    client: TestClient, caplog: pytest.LogCaptureFixture, transport: str
) -> None:
    service = AsyncMock(spec=GradeReview)
    client.app.dependency_overrides[get_grade_review] = lambda: service
    correlation = str(uuid4())
    headers = {
        "Origin": "http://localhost:3000",
        "X-Request-ID": correlation,
        "Authorization": f"Bearer {PRIVATE}",
        "Cookie": f"session={PRIVATE}",
    }
    with caplog.at_level(logging.INFO, logger="interview_hub"):
        if transport == "query":
            response = client.get("/api/v1/questions", params={PRIVATE: PRIVATE}, headers=headers)
        else:
            response = client.post(
                "/api/v1/reviews/grade",
                json={
                    "questionId": "js-promises-001",
                    "rating": "good",
                    "requestId": str(uuid4()),
                    PRIVATE: PRIVATE,
                },
                headers=headers,
            )
    assert response.status_code == 422
    assert response.json()["error"]["details"] == [
        {"location": [transport, "<extra>"], "type": "extra_forbidden"}
    ]
    assert response.json()["requestId"] == response.headers["x-request-id"] == correlation
    assert response.headers["access-control-allow-origin"] == headers["Origin"]
    records = [record for record in caplog.records if record.name == "interview_hub.requests"]
    assert len(records) == 1
    rendered = JsonFormatter().format(records[0])
    entry = json.loads(rendered)
    assert entry["requestId"] == correlation
    assert entry["statusCode"] == 422 and entry["durationMs"] >= 0
    assert entry["errorCode"] == "validation_error"
    assert PRIVATE not in response.text + rendered + caplog.text
    service.execute.assert_not_called()


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/questions/%2e%2e%2f.env",
        "/api/v1/questions/%252e%252e%252f.env",
        "/api/v1/questions/%2Fprivate%2Fsecret",
        "/api/v1/questions/..%5Csecret",
        "/content/questions/private.md",
        "/.env",
    ],
)
def test_paths_never_serve_files_or_echo_request_text(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code in {404, 422}
    assert set(response.json()) == {"error", "requestId"}
    assert "private" not in response.text and ".env" not in response.text


@pytest.mark.parametrize("origin", ["null", "https://localhost:3000", "http://localhost:3000.evil"])
def test_grade_preflight_cannot_reach_application(client: TestClient, origin: str) -> None:
    service = AsyncMock(spec=GradeReview)
    client.app.dependency_overrides[get_grade_review] = lambda: service
    response = client.options(
        "/api/v1/reviews/grade",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type,X-Request-ID",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-credentials" not in response.headers
    service.execute.assert_not_called()


@pytest.mark.parametrize(
    "content_type", [None, "text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_simple_cross_origin_posts_cannot_grade_without_json_content_type(
    client: TestClient, content_type: str | None
) -> None:
    # A browser can send a simple POST without a successful CORS preflight.
    # Keep FastAPI's strict Content-Type boundary so it cannot mutate progress.
    service = AsyncMock(spec=GradeReview)
    client.app.dependency_overrides[get_grade_review] = lambda: service
    headers = {"Origin": "https://untrusted.invalid"}
    if content_type is not None:
        headers["Content-Type"] = content_type
    response = client.post(
        "/api/v1/reviews/grade",
        content=json.dumps(
            {"questionId": "js-promises-001", "rating": "good", "requestId": str(uuid4())}
        ),
        headers=headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "access-control-allow-origin" not in response.headers
    service.execute.assert_not_called()
