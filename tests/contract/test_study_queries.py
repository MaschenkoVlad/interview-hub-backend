"""B-08 HTTP shapes, validation and safe read failures without PostgreSQL."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.api.dependencies import get_due_reviews, get_statistics_overview
from app.application.content.catalog import Page, Pagination
from app.application.statistics.get_overview import (
    Coverage,
    GetStatisticsOverview,
    StatisticsOverview,
)
from app.application.study.grade_review import ProfileUnavailable
from app.application.study.list_due_reviews import DueQuestion, ListDueReviews
from app.domain.study.queries import RatingDistribution

DUE = "/api/v1/reviews/due"
OVERVIEW = "/api/v1/statistics/overview"


@pytest.fixture
def read_services(catalog_client):
    due = AsyncMock(spec=ListDueReviews)
    question = catalog_client.app.state.content_repository.get_published_question("js-promises-001")
    due.execute.return_value = Page(
        (DueQuestion(question, datetime(2026, 12, 27, 12, tzinfo=UTC)),), 3, 1, 1
    )
    overview = AsyncMock(spec=GetStatisticsOverview)
    overview.execute.return_value = StatisticsOverview(
        4, RatingDistribution(1, 0, 2, 1), Coverage(1, 3, 1 / 3), 1
    )
    catalog_client.app.dependency_overrides[get_due_reviews] = lambda: due
    catalog_client.app.dependency_overrides[get_statistics_overview] = lambda: overview
    yield due, overview
    catalog_client.app.dependency_overrides.clear()


def test_due_response_reuses_public_summary_without_answer_or_scheduler(
    catalog_client, read_services
):
    response = catalog_client.get(DUE, params={"offset": 1, "limit": 1})
    assert response.status_code == 200
    body = response.json()
    assert {key: body[key] for key in ("total", "offset", "limit")} == {
        "total": 3,
        "offset": 1,
        "limit": 1,
    }
    summary = catalog_client.get(
        "/api/v1/questions", params={"topic": "javascript-promises"}
    ).json()["items"][0]
    assert body["items"] == [{"question": summary, "dueAt": "2026-12-27T12:00:00Z"}]
    assert set(body) == {"items", "total", "offset", "limit"}
    read_services[0].execute.assert_awaited_once_with(Pagination(1, 1))


def test_overview_exact_camel_case_fields_and_factual_counts(catalog_client, read_services):
    response = catalog_client.get(OVERVIEW)
    assert response.status_code == 200
    assert response.json() == {
        "totalAttempts": 4,
        "ratingDistribution": {"again": 1, "hard": 0, "good": 2, "easy": 1},
        "coverage": {"reviewedQuestions": 1, "publishedQuestions": 3, "ratio": 1 / 3},
        "dueCount": 1,
    }
    read_services[1].execute.assert_awaited_once_with()


def test_empty_reads_are_successful_with_explicit_zero_counts_and_null_ratio(
    catalog_client, read_services
):
    due, overview = read_services
    due.execute.return_value = Page((), 0, 0, 20)
    overview.execute.return_value = StatisticsOverview(
        0, RatingDistribution(), Coverage(0, 0, None), 0
    )
    assert catalog_client.get(DUE).json() == {"items": [], "total": 0, "offset": 0, "limit": 20}
    assert catalog_client.get(OVERVIEW).json() == {
        "totalAttempts": 0,
        "ratingDistribution": {"again": 0, "hard": 0, "good": 0, "easy": 0},
        "coverage": {"reviewedQuestions": 0, "publishedQuestions": 0, "ratio": None},
        "dueCount": 0,
    }


@pytest.mark.parametrize(
    "path,params",
    [
        (DUE, params)
        for params in (
            {"offset": -1},
            {"limit": 0},
            {"limit": 101},
            {"limit": "abc"},
            {"offset": "1.5"},
            {"profileId": "private"},
            {"now": "2027-01-01"},
            {"topic": "js"},
        )
    ]
    + [
        (OVERVIEW, {"profileId": "private"}),
        (OVERVIEW, {"offset": 0}),
        (OVERVIEW, {"from": "2027-01-01"}),
    ],
)
def test_invalid_or_unsupported_query_rejected_before_reads(
    catalog_client, read_services, path, params
):
    response = catalog_client.get(path, params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["requestId"] == response.headers["x-request-id"]
    for service in read_services:
        service.execute.assert_not_called()


@pytest.mark.parametrize("path,index", [(DUE, 0), (OVERVIEW, 1)])
@pytest.mark.parametrize(
    "error,status,code",
    [
        (ProfileUnavailable(), 503, "profile_unavailable"),
        (RuntimeError("PRIVATE DATABASE DETAILS"), 500, "internal_error"),
    ],
)
def test_read_errors_preserve_envelope_correlation_and_cors(
    catalog_client, read_services, path, index, error, status, code, caplog
):
    read_services[index].execute.side_effect = error
    correlation = str(uuid4())
    response = catalog_client.get(
        path, headers={"X-Request-ID": correlation, "Origin": "http://localhost:3000"}
    )
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["details"] is None
    assert response.json()["requestId"] == response.headers["x-request-id"] == correlation
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "PRIVATE" not in response.text + caplog.text
