from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_allowed_origin_can_read_response_and_request_id(client: TestClient, origin: str) -> None:
    response = client.get("/healthz", headers={"Origin": origin})
    assert response.headers["Access-Control-Allow-Origin"] == origin
    assert "X-Request-ID" in response.headers["Access-Control-Expose-Headers"]
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_preflight_includes_correlation_id(client: TestClient) -> None:
    response = client.options(
        "/healthz",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Request-ID",
        },
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert UUID(response.headers["X-Request-ID"])


@pytest.mark.parametrize(
    "origin",
    ["https://example.com", "http://localhost:3001", "http://localhost:3000.example.com", "null"],
)
def test_unlisted_origins_are_not_allowed(client: TestClient, origin: str) -> None:
    response = client.get("/healthz", headers={"Origin": origin})
    assert "Access-Control-Allow-Origin" not in response.headers
    preflight = client.options(
        "/healthz",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    assert preflight.status_code == 400
    assert "Access-Control-Allow-Origin" not in preflight.headers
    assert UUID(preflight.headers["X-Request-ID"])


def test_configured_origin_replaces_defaults() -> None:
    with TestClient(create_app(Settings(cors_allowed_origins=["http://localhost:3100"]))) as client:
        allowed = client.get("/healthz", headers={"Origin": "http://localhost:3100"})
        rejected = client.get("/healthz", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:3100"
    assert "Access-Control-Allow-Origin" not in rejected.headers
