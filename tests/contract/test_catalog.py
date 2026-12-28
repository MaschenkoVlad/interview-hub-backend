"""HTTP behavior through real file adapter, startup wiring and response DTOs."""

from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_lists_have_bounded_pages_and_camel_case_summaries(catalog_client: TestClient) -> None:
    for endpoint, count in (("tracks", 2), ("topics", 2), ("questions", 3)):
        response = catalog_client.get(f"/api/v1/{endpoint}", params={"offset": 1, "limit": 1})
        assert response.status_code == 200
        page = response.json()
        assert set(page) == {"items", "total", "offset", "limit"}
        assert (page["total"], page["offset"], page["limit"]) == (count, 1, 1)
        assert len(page["items"]) == 1
    question = catalog_client.get("/api/v1/questions").json()["items"][0]
    assert set(question) == {
        "id",
        "slug",
        "title",
        "topicId",
        "conceptId",
        "difficulty",
        "priority",
        "estimatedMinutes",
        "contentRevision",
    }
    track = catalog_client.get("/api/v1/tracks").json()["items"][0]
    assert track["topics"][0] == {"topicId": "javascript-event-loop", "weight": 3}


def test_question_detail_preserves_markdown_metadata_and_maps_all_sections(
    catalog_client: TestClient,
) -> None:
    response = catalog_client.get("/api/v1/questions/js-promises-001")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "js-promises-001"
    assert body["contentRevision"] == 1
    assert body["lastVerifiedAt"] == "2026-12-21"
    assert body["technologyVersion"]
    assert isinstance(body["previouslyDifficult"], bool)
    assert isinstance(body["tags"], list) and isinstance(body["prerequisites"], list)
    assert body["sourceLinks"][0]["url"].startswith("https://")
    assert set(body["answer"]) == {
        "quick",
        "standard",
        "deepDive",
        "codeExamples",
        "seniorNotes",
        "pitfalls",
    }
    assert body["answer"]["quick"] and body["answer"]["standard"]
    assert "```javascript" in body["answer"]["codeExamples"]
    assert "answerKey" not in body and "status" not in body
    repository = catalog_client.app.state.content_repository
    question = repository.get_published_question(body["id"])
    for section, field in (
        ("Quick Answer", "quick"),
        ("Standard Answer", "standard"),
        ("Deep Dive", "deepDive"),
        ("Code Examples", "codeExamples"),
        ("Senior Notes", "seniorNotes"),
        ("Pitfalls", "pitfalls"),
    ):
        assert body["answer"][field] == question.sections.get(section)


def test_alias_is_200_with_canonical_body_without_duplicate_listing(
    catalog_client: TestClient,
) -> None:
    response = catalog_client.get("/api/v1/questions/retired-promise", follow_redirects=False)
    assert response.status_code == 200
    assert response.json() == catalog_client.get("/api/v1/questions/js-promises-001").json()
    assert catalog_client.get("/api/v1/questions").json()["total"] == 3


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_unpublished_question_is_indistinguishable_from_unknown(
    catalog_client: TestClient, status: str
) -> None:
    response = catalog_client.get(f"/api/v1/questions/hidden-{status}")
    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "Not Found",
        "details": None,
    }
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    listing = catalog_client.get("/api/v1/questions").text
    assert "hidden-" not in listing and "PRIVATE CARD TEXT" not in listing
    # A private core-priority question must not expose the promises topic via this filter.
    topics = catalog_client.get("/api/v1/topics?priority=core").json()
    assert [item["id"] for item in topics["items"]] == ["javascript-event-loop"]


def test_combined_filters_total_and_stable_offset_boundaries(catalog_client: TestClient) -> None:
    response = catalog_client.get(
        "/api/v1/questions",
        params={"topic": "javascript-promises", "difficulty": "senior", "priority": "optional"},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == "js-promises-002"
    first = catalog_client.get("/api/v1/questions?topic=javascript-promises&limit=1").json()
    second = catalog_client.get(
        "/api/v1/questions?topic=javascript-promises&limit=1&offset=1"
    ).json()
    assert first["total"] == second["total"] == 2
    assert first["items"][0]["id"] == "js-promises-001"
    assert second["items"][0]["id"] == "js-promises-002"
    beyond = catalog_client.get("/api/v1/questions?offset=3&limit=100").json()
    assert beyond == {"items": [], "total": 3, "offset": 3, "limit": 100}
    topics = catalog_client.get("/api/v1/topics?track=senior-frontend&priority=optional").json()
    assert [t["id"] for t in topics["items"]] == ["javascript-promises"]


@pytest.mark.parametrize("query", ["topic=unknown", "topic=javascript-promises&priority=core"])
def test_no_matching_questions_return_empty_page(catalog_client: TestClient, query: str) -> None:
    response = catalog_client.get(f"/api/v1/questions?{query}")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "offset": 0, "limit": 20}


def test_unknown_track_returns_empty_topics(catalog_client: TestClient) -> None:
    assert catalog_client.get("/api/v1/topics?track=unknown").json()["items"] == []


def test_topic_detail_contains_only_its_concepts_sorted_by_id(catalog_client: TestClient) -> None:
    response = catalog_client.get("/api/v1/topics/javascript-promises")
    assert response.status_code == 200
    concepts = response.json()["concepts"]
    assert [c["id"] for c in concepts] == ["js-async-await", "js-promise-execution"]
    assert all(c["topicId"] == "javascript-promises" for c in concepts)
    assert all(isinstance(c["prerequisites"], list) for c in concepts)


@pytest.mark.parametrize("endpoint", ["questions/unknown", "topics/unknown"])
def test_unknown_detail_is_correlated_404(catalog_client: TestClient, endpoint: str) -> None:
    response = catalog_client.get(f"/api/v1/{endpoint}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    assert UUID(response.json()["requestId"])


@pytest.mark.parametrize("endpoint", ["tracks", "topics", "questions"])
@pytest.mark.parametrize(
    "query", ["offset=-1", "offset=x", "limit=0", "limit=101", "limit=1.5", "unknown=secret"]
)
def test_invalid_pagination_and_unknown_query_are_safe_422(
    catalog_client: TestClient, endpoint: str, query: str
) -> None:
    response = catalog_client.get(f"/api/v1/{endpoint}?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["details"][0]["location"][0] == "query"
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    assert "secret" not in response.text


@pytest.mark.parametrize(
    "path",
    [
        "questions?difficulty=expert",
        "questions?priority=high",
        "topics?priority=high",
        "questions?topic=../private",
        "topics?track=../private",
        "questions/INVALID",
        "topics/INVALID",
    ],
)
def test_invalid_filters_and_path_identifiers(catalog_client: TestClient, path: str) -> None:
    response = catalog_client.get(f"/api/v1/{path}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_canonical_review_pilot_is_empty_but_taxonomy_is_available(client: TestClient) -> None:
    assert client.get("/api/v1/questions").json()["items"] == []
    assert client.get("/api/v1/questions/js-event-loop-001").status_code == 404
    assert client.get("/api/v1/topics").json()["total"] == 2
    assert client.get("/api/v1/topics?priority=core").json()["total"] == 0


def test_truly_empty_catalog_has_empty_pages(public_catalog: Path) -> None:
    for path in (public_catalog / "questions").rglob("*.md"):
        path.unlink()  # Only isolated test copies.
    for name in ("tracks", "topics", "concepts"):
        (public_catalog / f"taxonomy/{name}.yaml").write_text(f"{name}: []\n", encoding="utf-8")
    (public_catalog / "aliases.yaml").write_text("aliases: []\n", encoding="utf-8")
    with TestClient(create_app(Settings(content_dir=public_catalog))) as client:
        for name in ("tracks", "topics", "questions"):
            response = client.get(f"/api/v1/{name}")
            assert response.status_code == 200
            assert response.json() == {"items": [], "total": 0, "offset": 0, "limit": 20}


def test_requests_use_snapshot_without_filesystem_reads(catalog_client: TestClient) -> None:
    with (
        patch.object(Path, "read_text", side_effect=AssertionError("read during request")),
        patch.object(Path, "walk", side_effect=AssertionError("scan during request")),
    ):
        for path in (
            "tracks",
            "topics",
            "topics/javascript-promises",
            "questions",
            "questions/js-promises-001",
        ):
            assert catalog_client.get(f"/api/v1/{path}").status_code == 200


@pytest.mark.parametrize("path", ["questions", "questions/missing", "questions?limit=0"])
def test_catalog_cors_for_success_and_errors(catalog_client: TestClient, path: str) -> None:
    response = catalog_client.get(f"/api/v1/{path}", headers={"Origin": "http://localhost:3000"})
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert "X-Request-ID" in response.headers["Access-Control-Expose-Headers"]
    assert "Access-Control-Allow-Credentials" not in response.headers
    denied = catalog_client.get(f"/api/v1/{path}", headers={"Origin": "https://example.com"})
    assert "Access-Control-Allow-Origin" not in denied.headers


def test_catalog_remains_read_only_with_grade_post_cors(catalog_client: TestClient) -> None:
    response = catalog_client.post("/api/v1/questions", json={"title": "private"})
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert response.headers["Allow"] == "GET"
    # CORS is application-wide; actual catalog POST still returns 405 above.
    for method, status in (("GET", 200), ("POST", 200), ("DELETE", 400)):
        response = catalog_client.options(
            "/api/v1/questions",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "X-Request-ID",
            },
        )
        assert response.status_code == status
