from uuid import UUID

from fastapi.testclient import TestClient


def test_health_is_available_without_database_or_frontend(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert UUID(response.headers["X-Request-ID"])


def test_request_ids_are_unique(client: TestClient) -> None:
    first = client.get("/healthz")
    second = client.get("/healthz")
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_valid_correlation_id_is_preserved(client: TestClient) -> None:
    request_id = "d08c8729-99d9-48b2-8c55-4534805d13b4"
    response = client.get("/healthz", headers={"X-Request-ID": request_id})
    assert response.headers["X-Request-ID"] == request_id


def test_untrusted_correlation_id_is_replaced(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "user-controlled-text"})
    assert UUID(response.headers["X-Request-ID"])


def test_duplicate_correlation_headers_are_replaced(client: TestClient) -> None:
    ids = ["d08c8729-99d9-48b2-8c55-4534805d13b4", "0f590ecd-3bc5-49ed-98e0-a4af0ad2b838"]
    response = client.get("/healthz", headers=[("X-Request-ID", value) for value in ids])
    assert UUID(response.headers["X-Request-ID"])
    assert response.headers["X-Request-ID"] not in ids
