import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[2]


def test_openapi_matches_pinned_snapshot(app: FastAPI) -> None:
    artifact = ROOT / "docs/openapi/v0.4.0.json"
    schema = app.openapi()
    assert schema == json.loads(artifact.read_text(encoding="utf-8"))
    assert schema["info"]["version"] == "0.4.0"
    expected = {
        "/healthz": "getHealth",
        "/api/v1/tracks": "listTracks",
        "/api/v1/topics": "listTopics",
        "/api/v1/topics/{slug}": "getTopic",
        "/api/v1/questions": "listQuestions",
        "/api/v1/questions/{id}": "getQuestion",
        "/api/v1/reviews/grade": "gradeReview",
        "/api/v1/reviews/due": "listDueReviews",
        "/api/v1/statistics/overview": "getStatisticsOverview",
    }
    assert set(schema["paths"]) == set(expected)
    for path, operation_id in expected.items():
        method = "post" if operation_id == "gradeReview" else "get"
        assert set(schema["paths"][path]) == {method}
        assert schema["paths"][path][method]["operationId"] == operation_id


@pytest.mark.parametrize("version", ["0.1.0", "0.2.0", "0.3.0"])
def test_semantic_diff_preserves_every_previous_path_and_schema(app: FastAPI, version: str) -> None:
    previous = json.loads((ROOT / f"docs/openapi/v{version}.json").read_text(encoding="utf-8"))
    current = app.openapi()
    for path, definition in previous["paths"].items():
        assert current["paths"][path] == definition
    for name, definition in previous["components"]["schemas"].items():
        assert current["components"]["schemas"][name] == definition


def test_openapi_describes_parameters_camel_case_and_actual_error_envelope(app: FastAPI) -> None:
    schema = app.openapi()
    definitions = schema["components"]["schemas"]
    assert "HTTPValidationError" not in definitions
    assert set(definitions["ErrorResponse"]["properties"]) == {"error", "requestId"}
    assert definitions["ErrorResponse"]["properties"]["requestId"]["format"] == "uuid"
    for path, item in schema["paths"].items():
        if path == "/healthz" or "get" not in item:
            continue
        responses = item["get"]["responses"]
        for code in ("422", "500"):
            assert responses[code]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorResponse"
            }
        if "{" in path:
            assert responses["404"]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorResponse"
            }
        elif path != "/api/v1/statistics/overview":
            params = {p["name"]: p for p in item["get"]["parameters"]}
            assert params["offset"]["schema"]["minimum"] == 0
            assert params["offset"]["schema"]["default"] == 0
            assert params["limit"]["schema"]["minimum"] == 1
            assert params["limit"]["schema"]["maximum"] == 100
            assert params["limit"]["schema"]["default"] == 20
    params = schema["paths"]["/api/v1/questions"]["get"]["parameters"]
    assert {p["name"] for p in params} == {"offset", "limit", "topic", "difficulty", "priority"}
    properties = definitions["QuestionResponse"]["properties"]
    assert {
        "topicId",
        "conceptId",
        "contentRevision",
        "sourceLinks",
        "lastVerifiedAt",
    } <= properties.keys()
    assert not any("_" in name for name in properties)
    assert properties["lastVerifiedAt"]["anyOf"][0]["format"] == "date"
    assert set(definitions["QuestionPage"]["required"]) == {"items", "total", "offset", "limit"}


def test_grade_contract_describes_exact_body_response_and_errors(app: FastAPI) -> None:
    schema = app.openapi()
    definitions = schema["components"]["schemas"]
    request = definitions["GradeReviewRequest"]
    assert (
        set(request["required"])
        == set(request["properties"])
        == {"questionId", "rating", "requestId"}
    )
    assert request["additionalProperties"] is False
    assert request["properties"]["requestId"]["format"] == "uuid"
    response = definitions["GradeReviewResponse"]
    assert (
        set(response["required"])
        == set(response["properties"])
        == {"questionId", "rating", "reviewedAt", "nextDueAt", "reviewEventId"}
    )
    assert response["properties"]["reviewEventId"]["format"] == "uuid"
    for field in ("reviewedAt", "nextDueAt"):
        assert response["properties"][field]["format"] == "date-time"
    assert definitions["Rating"]["enum"] == ["again", "hard", "good", "easy"]
    operation = schema["paths"]["/api/v1/reviews/grade"]["post"]
    assert operation["requestBody"]["required"] is True
    assert set(operation["responses"]) == {"200", "404", "409", "422", "500", "503"}
    for status in ("404", "409", "422", "500", "503"):
        assert operation["responses"][status]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse"
        }


def test_schema_generation_never_starts_content_adapter(app: FastAPI) -> None:
    with patch("app.composition.build_content_index", side_effect=AssertionError("content load")):
        assert app.openapi()["paths"]


def test_due_and_statistics_contract_has_exact_read_shapes(app: FastAPI) -> None:
    schema = app.openapi()
    definitions = schema["components"]["schemas"]
    due = definitions["DueReviewResponse"]
    assert set(due["required"]) == set(due["properties"]) == {"question", "dueAt"}
    assert due["properties"]["dueAt"]["format"] == "date-time"
    assert due["properties"]["question"] == {"$ref": "#/components/schemas/QuestionSummary"}
    assert set(definitions["DueReviewPage"]["required"]) == {"items", "total", "offset", "limit"}
    overview = definitions["StatisticsOverviewResponse"]
    assert (
        set(overview["required"])
        == set(overview["properties"])
        == {"totalAttempts", "ratingDistribution", "coverage", "dueCount"}
    )
    assert set(definitions["RatingDistributionResponse"]["required"]) == {
        "again",
        "hard",
        "good",
        "easy",
    }
    ratio = definitions["CoverageResponse"]["properties"]["ratio"]
    assert ratio["anyOf"] == [{"maximum": 1.0, "minimum": 0.0, "type": "number"}, {"type": "null"}]
    for path in ("/api/v1/reviews/due", "/api/v1/statistics/overview"):
        operation = schema["paths"][path]["get"]
        assert "requestBody" not in operation
        assert set(operation["responses"]) == {"200", "422", "500", "503"}
        assert operation["responses"]["503"]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse"
        }
    assert not schema["paths"]["/api/v1/statistics/overview"]["get"].get("parameters")


def test_export_is_deterministic_environment_independent_and_check_never_writes(
    tmp_path: Path,
) -> None:
    output = tmp_path / "schema.json"
    command = [sys.executable, str(ROOT / "scripts/export_openapi.py"), "--output", str(output)]
    environment = {
        **os.environ,
        "API_PORT": "invalid",
        "CONTENT_DIR": "/missing-content",
        "DATABASE_URL": "invalid",
        "CORS_ALLOWED_ORIGINS": "*",
    }
    for _ in range(2):
        result = subprocess.run(
            command, env=environment, capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr
        assert output.read_bytes() == (ROOT / "docs/openapi/v0.4.0.json").read_bytes()
    result = subprocess.run([*command, "--check"], capture_output=True, text=True, check=False)
    assert result.returncode == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    data["paths"]["/api/v1/questions"]["get"]["operationId"] = "unexpectedChange"
    output.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    changed = output.read_bytes()
    result = subprocess.run([*command, "--check"], capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert "unexpectedChange" in result.stderr and "listQuestions" in result.stderr
    assert output.read_bytes() == changed
    output.unlink()
    result = subprocess.run([*command, "--check"], capture_output=True, text=True, check=False)
    assert result.returncode == 1 and "Missing OpenAPI artifact" in result.stderr
    assert not output.exists()
