import json
import logging
from uuid import UUID

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/missing", 404, "not_found"),
        ("POST", "/healthz", 405, "method_not_allowed"),
    ],
)
def test_http_errors_share_envelope(
    client: TestClient, method: str, path: str, status: int, code: str
) -> None:
    response = client.request(method, path)
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error", "requestId"}
    assert body["error"]["code"] == code
    assert body["error"]["details"] is None
    assert body["requestId"] == response.headers["X-Request-ID"]
    assert UUID(body["requestId"])
    if status == 405:
        assert response.headers["Allow"] == "GET"


def test_validation_errors_do_not_echo_input(app: FastAPI) -> None:
    @app.get("/test-validation")
    async def validate(count: int) -> dict[str, int]:
        return {"count": count}

    with TestClient(app) as client:
        response = client.get("/test-validation", params={"count": "private-input"})
    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "validation_error",
        "message": "Request validation failed",
        "details": [{"location": ["query", "count"], "type": "int_parsing"}],
    }
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    assert "private-input" not in response.text


def test_http_exception_details_are_not_exposed(app: FastAPI) -> None:
    @app.get("/test-http-error")
    async def fail() -> None:
        raise HTTPException(status_code=400, detail="private-exception-detail")

    with TestClient(app) as client:
        response = client.get("/test-http-error")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "http_error"
    assert "private-exception-detail" not in response.text


def test_unexpected_error_has_cors_and_safe_correlated_log(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    @app.get("/test-failure")
    async def fail() -> None:
        raise RuntimeError("private-database-password")

    with caplog.at_level(logging.INFO, logger="interview_hub.requests"), TestClient(app) as client:
        response = client.get(
            "/test-failure?token=private-query", headers={"Origin": "http://localhost:3000"}
        )
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Internal server error",
        "details": None,
    }
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    records = [record for record in caplog.records if record.name == "interview_hub.requests"]
    assert len(records) == 1
    formatted = JsonFormatter().format(records[0])
    entry = json.loads(formatted)
    assert entry["requestId"] == response.headers["X-Request-ID"]
    assert entry["statusCode"] == 500
    assert entry["errorCode"] == "internal_error"
    assert entry["route"] == "/test-failure"
    assert entry["durationMs"] >= 0
    assert entry["timestamp"].endswith("+00:00")
    assert "private-" not in response.text + formatted + caplog.text


def test_unmatched_path_and_body_are_not_logged(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="interview_hub.requests"):
        client.post("/private-path?token=private-query", content="private-body")
    records = [record for record in caplog.records if record.name == "interview_hub.requests"]
    entry = JsonFormatter().format(records[0])
    assert json.loads(entry)["route"] is None
    assert "private-" not in entry
