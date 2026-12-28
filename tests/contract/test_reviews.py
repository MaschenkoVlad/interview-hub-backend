"""Review DTOs, normalized failures and browser access without a database."""

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_grade_review
from app.application.study.grade_review import (
    GradeReview,
    GradeReviewResult,
    ProfileUnavailable,
    ReviewConflict,
)
from app.domain.study.entities import Rating


def payload():
    return {"questionId": "js-promises-001", "rating": "good", "requestId": str(uuid4())}


@pytest.fixture
def review_service(catalog_client):
    service = AsyncMock(spec=GradeReview)
    service.execute.return_value = GradeReviewResult(
        "js-promises-001",
        Rating.GOOD,
        datetime(2026, 12, 27, 12, tzinfo=UTC),
        datetime(2026, 12, 27, 12, 10, tzinfo=UTC),
        uuid4(),
    )
    catalog_client.app.dependency_overrides[get_grade_review] = lambda: service
    yield service
    catalog_client.app.dependency_overrides.clear()


def test_grade_response_request_and_correlation_are_separate(catalog_client, review_service):
    body = payload()
    correlation = str(uuid4())
    response = catalog_client.post(
        "/api/v1/reviews/grade", json=body, headers={"X-Request-ID": correlation}
    )
    assert response.status_code == 200
    assert response.json() == {
        "questionId": "js-promises-001",
        "rating": "good",
        "reviewedAt": "2026-12-27T12:00:00Z",
        "nextDueAt": "2026-12-27T12:10:00Z",
        "reviewEventId": str(review_service.execute.return_value.review_event_id),
    }
    command = review_service.execute.call_args.args[0]
    assert command.request_id == UUID(body["requestId"])
    assert command.question_id == body["questionId"] and command.rating == Rating.GOOD
    assert response.headers["x-request-id"] == correlation
    for field in ("reviewedAt", "nextDueAt"):
        assert datetime.fromisoformat(response.json()[field]).utcoffset() == timedelta(0)


@pytest.mark.parametrize("rating", ["again", "hard", "good", "easy"])
def test_all_rating_strings_reach_application(catalog_client, review_service, rating):
    response = catalog_client.post("/api/v1/reviews/grade", json={**payload(), "rating": rating})
    assert response.status_code == 200
    assert review_service.execute.call_args.args[0].rating == Rating(rating)


@pytest.mark.parametrize(
    "change",
    [
        {"requestId": "invalid"},
        {"requestId": 42},
        {"requestId": None},
        {"rating": "Good"},
        {"rating": 3},
        {"rating": "correct"},
        {"questionId": "../private"},
        {"questionId": "x" * 129},
        {"questionId": ""},
        {"reviewedAt": "2026-12-27T00:00:00Z"},
        {"profileId": str(uuid4())},
    ],
)
def test_invalid_body_is_safe_422_without_application(catalog_client, review_service, change):
    response = catalog_client.post("/api/v1/reviews/grade", json={**payload(), **change})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["requestId"] == response.headers["x-request-id"]
    assert all(set(issue) == {"location", "type"} for issue in response.json()["error"]["details"])
    assert "../private" not in response.text
    review_service.execute.assert_not_called()


@pytest.mark.parametrize(
    "body", [None, {}, [], {"question_id": "q", "rating": "good", "request_id": str(uuid4())}]
)
def test_required_fields_and_only_camel_case(catalog_client, review_service, body):
    response = catalog_client.post("/api/v1/reviews/grade", json=body)
    assert response.status_code == 422
    review_service.execute.assert_not_called()


def test_malformed_json_has_safe_error(catalog_client, review_service):
    response = catalog_client.post(
        "/api/v1/reviews/grade",
        content='{"private-secret"',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422 and "private-secret" not in response.text
    review_service.execute.assert_not_called()


@pytest.mark.parametrize(
    "question_id", ["missing", "hidden-draft", "hidden-review", "hidden-archived"]
)
def test_unavailable_questions_return_404_before_database(catalog_client, question_id):
    response = catalog_client.post(
        "/api/v1/reviews/grade", json={**payload(), "questionId": question_id}
    )
    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "Not Found",
        "details": None,
    }


@pytest.mark.parametrize(
    "error,status,code",
    [
        (ReviewConflict(), 409, "review_request_conflict"),
        (ProfileUnavailable(), 503, "profile_unavailable"),
        (RuntimeError("PRIVATE DATABASE PARAMETERS"), 500, "internal_error"),
    ],
)
def test_failure_envelopes_cors_and_logs(
    catalog_client, review_service, caplog, error, status, code
):
    review_service.execute.side_effect = error
    correlation = str(uuid4())
    with caplog.at_level(logging.INFO, logger="interview_hub"):
        response = catalog_client.post(
            "/api/v1/reviews/grade",
            json=payload(),
            headers={"X-Request-ID": correlation, "Origin": "http://localhost:3000"},
        )
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["details"] is None
    assert response.json()["requestId"] == correlation
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "PRIVATE" not in response.text + caplog.text
    assert "js-promises-001" not in caplog.text
    assert any(getattr(record, "error_code", None) == code for record in caplog.records)


@pytest.mark.parametrize(
    "origin,method,status",
    [
        ("http://localhost:3000", "POST", 200),
        ("https://example.com", "POST", 400),
        ("http://localhost:3000", "DELETE", 400),
    ],
)
def test_review_preflight_remains_restricted(client: TestClient, origin, method, status):
    response = client.options(
        "/api/v1/reviews/grade",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "Content-Type,X-Request-ID",
        },
    )
    assert response.status_code == status
    assert response.headers["access-control-allow-methods"] == "GET, POST"
    assert "access-control-allow-credentials" not in response.headers
    if status == 200:
        assert response.headers["access-control-allow-origin"] == origin
