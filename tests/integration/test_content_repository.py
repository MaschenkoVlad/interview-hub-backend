"""File adapter, CLI and startup checks against isolated content trees; no DB."""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import FrozenInstanceError
from datetime import date
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import yaml
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.content.ports import ContentRepository
from app.infrastructure.content.content_index import build_content_index
from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.file_repository import FileContentRepository
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
PROMISE = "js-promises-001"
AWAIT = "js-promises-002"
EVENT = "js-event-loop-001"
RETIRED = "js-retired-001"


def card_path(root: Path, question_id: str) -> Path:
    return next((root / "questions").rglob(f"{question_id}.md"))


def update_card(root: Path, question_id: str, **changes: Any) -> None:
    path = card_path(root, question_id)
    _, frontmatter, body = path.read_text(encoding="utf-8").split("---", maxsplit=2)
    data = yaml.safe_load(frontmatter)
    data.update(changes)
    path.write_text(
        "---\n" + yaml.safe_dump(data, sort_keys=False) + "---" + body, encoding="utf-8"
    )


def write_yaml(root: Path, name: str, data: object) -> None:
    (root / name).write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def add_retired_alias(root: Path) -> None:
    source = card_path(root, PROMISE).read_text(encoding="utf-8")
    path = root / "questions" / f"{RETIRED}.md"
    path.write_text(source, encoding="utf-8")
    update_card(root, RETIRED, id=RETIRED, slug="retired-question", status="archived")
    write_yaml(root, "aliases.yaml", {"aliases": [{"from_id": RETIRED, "to_id": PROMISE}]})


@pytest.fixture
def catalog(pilot_catalog: Path) -> Path:
    root = pilot_catalog
    # Publication is simulated ONLY in isolated test copies, never in canonical content.
    for path in (root / "questions").rglob("*.md"):
        update_card(root, path.stem, status="published")
    return root


def test_catalog_metadata_indexes_and_filter_intersection(catalog: Path) -> None:
    index = build_content_index(catalog)
    repository: ContentRepository = FileContentRepository(index)
    assert list(index.by_id) == [EVENT, PROMISE, AWAIT]
    assert index.total_cards == 3
    assert [q.id for q in repository.list_questions("javascript-promises")] == [PROMISE, AWAIT]
    assert repository.list_questions(track_id="senior-frontend") == repository.list_questions()
    assert [
        q.id
        for q in repository.list_questions("javascript-event-loop", track_id="senior-full-stack")
    ] == [EVENT]
    assert repository.list_questions("missing") == ()
    assert repository.list_questions(track_id="missing") == ()
    assert repository.list_questions("missing", track_id="senior-frontend") == ()
    assert len(repository.list_topics()) == 2
    assert len(repository.list_tracks()) == 2
    assert len(repository.list_concepts()) == 3
    question = repository.get_published_question(PROMISE)
    assert question is not None
    assert question.last_verified_at == date(2026, 12, 21)
    assert question.source_references[0].title == "MDN: Promise() constructor"
    assert question.source_references[0].url.startswith("https://developer.mozilla.org/")
    assert question.technology_version
    assert question.content_revision == 1
    assert "```javascript" in question.sections["Code Examples"]


def test_index_and_nested_values_are_read_only(catalog: Path) -> None:
    index = build_content_index(catalog)
    question = index.by_id[PROMISE]
    with pytest.raises(TypeError):
        index.by_id[PROMISE] = question  # type: ignore[index]
    with pytest.raises(TypeError):
        index.by_topic["javascript-promises"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        index.by_track["senior-frontend"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        index.aliases[RETIRED] = PROMISE  # type: ignore[index]
    with pytest.raises(TypeError):
        question.sections["Quick Answer"] = "changed"  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        question.title = "changed"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        index.tracks[0].topics[0].weight = 100  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        question.source_references[0].title = "changed"  # type: ignore[misc]


def test_move_preserves_identity_and_deterministic_snapshot(catalog: Path) -> None:
    original = build_content_index(catalog)
    destination = catalog / "questions" / "different-topic" / "unrelated-name.md"
    destination.parent.mkdir()
    card_path(catalog, PROMISE).rename(destination)
    assert build_content_index(catalog) == original


def test_lookups_have_no_filesystem_io_and_rebuild_is_explicit(catalog: Path) -> None:
    repository = FileContentRepository(build_content_index(catalog))
    original = repository.get_published_question(PROMISE)
    update_card(catalog, PROMISE, title="Changed title", content_revision=2)
    with (
        patch.object(Path, "read_text", side_effect=AssertionError("read during lookup")),
        patch.object(Path, "walk", side_effect=AssertionError("scan during lookup")),
        patch.object(Path, "rglob", side_effect=AssertionError("scan during lookup")),
    ):
        for _ in range(3):
            assert repository.get_published_question(PROMISE) is original
            assert len(repository.list_questions()) == 3
            assert len(repository.list_questions("javascript-promises")) == 2
            assert len(repository.list_questions(track_id="senior-frontend")) == 3
    replacement = FileContentRepository(build_content_index(catalog)).get_published_question(
        PROMISE
    )
    assert replacement is not None and replacement.title == "Changed title"
    assert original is not None and original.content_revision == 1


@pytest.mark.parametrize(
    "question_id",
    [
        "../aliases.yaml",
        "../../etc/passwd",
        "/etc/passwd",
        "%2e%2e%2fsecret",
        "..\\secret",
        "",
        "unknown",
    ],
)
def test_client_strings_never_become_paths(catalog: Path, question_id: str) -> None:
    repository = FileContentRepository(build_content_index(catalog))
    with patch.object(Path, "read_text", side_effect=AssertionError("path-based lookup")):
        assert repository.get_published_question(question_id) is None
        assert repository.list_questions(question_id) == ()
        assert repository.list_questions(track_id=question_id) == ()


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_unpublished_cards_hidden_from_every_public_index(catalog: Path, status: str) -> None:
    update_card(catalog, AWAIT, status=status)
    index = build_content_index(catalog)
    assert FileContentRepository(index).get_published_question(AWAIT) is None
    assert AWAIT not in index.by_id
    assert all(q.id != AWAIT for group in index.by_topic.values() for q in group)
    assert all(q.id != AWAIT for group in index.by_track.values() for q in group)
    assert index.total_cards == 3


def test_actual_review_corpus_has_empty_public_index() -> None:
    index = build_content_index(ROOT / "content")
    assert 30 <= index.total_cards <= 50
    assert not index.by_id
    assert all(not values for values in index.by_topic.values())


def test_expanded_corpus_publication_and_http_pagination_in_isolated_copy(tmp_path: Path) -> None:
    root = tmp_path / "publication-preview"
    shutil.copytree(ROOT / "content", root)
    for path in (root / "questions").rglob("*.md"):
        update_card(root, path.stem, status="published")
    # Validate published-only reference rules too, without approving canonical files.
    index = build_content_index(root)
    expected = sorted(index.by_id)
    assert 30 <= len(expected) <= 50
    assert len(expected) == index.total_cards
    with TestClient(create_app(Settings(content_dir=root))) as client:
        received = []
        for offset in range(0, len(expected), 20):
            response = client.get("/api/v1/questions", params={"offset": offset, "limit": 20})
            assert response.status_code == 200
            page = response.json()
            assert page["total"] == len(expected)
            received.extend(item["id"] for item in page["items"])
        assert received == expected
        for question_id in expected:
            response = client.get(f"/api/v1/questions/{question_id}")
            assert response.status_code == 200
            detail = response.json()
            assert detail["id"] == question_id
            assert detail["answer"]["quick"].strip()
            assert detail["answer"]["standard"].strip()
            assert "```javascript" in detail["answer"]["codeExamples"]
            assert detail["sourceLinks"]


def test_content_build_never_opens_network_connections(catalog: Path) -> None:
    with patch("socket.socket", side_effect=AssertionError("network during content build")):
        assert len(build_content_index(catalog).by_id) == 3


def test_valid_empty_catalog(catalog: Path) -> None:
    for path in (catalog / "questions").rglob("*.md"):
        path.unlink()  # Only this test's temporary copies.
    for name in ("tracks", "topics", "concepts"):
        write_yaml(catalog, f"taxonomy/{name}.yaml", {name: []})
    index = build_content_index(catalog)
    assert index.total_cards == 0
    assert not index.by_id and not index.by_topic and not index.by_track


@pytest.mark.parametrize("field", ["id", "slug"])
def test_global_collisions_include_unpublished_cards(catalog: Path, field: str) -> None:
    original = yaml.safe_load(card_path(catalog, PROMISE).read_text().split("---")[1])
    update_card(catalog, AWAIT, status="draft", prerequisites=[], **{field: original[field]})
    with pytest.raises(ContentValidationError, match=f"duplicate_question_{field}"):
        build_content_index(catalog)


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"topic_id": "missing"}, "unknown_question_topic"),
        ({"concept_id": "missing"}, "unknown_question_concept"),
        ({"topic_id": "javascript-event-loop"}, "question_concept_topic_mismatch"),
        ({"prerequisites": ["missing"]}, "unknown_question_reference"),
        ({"prerequisites": [PROMISE]}, "invalid_card"),
        ({"prerequisites": [AWAIT]}, "prerequisite_cycle"),
        ({"unsupported": "value", "status": "draft"}, "invalid_card"),
    ],
)
def test_invalid_question_references_and_schema(
    catalog: Path, changes: dict[str, Any], code: str
) -> None:
    update_card(catalog, PROMISE, **changes)
    with pytest.raises(ContentValidationError, match=code):
        build_content_index(catalog)


@pytest.mark.parametrize("kind", ["tracks", "concepts"])
def test_taxonomy_topic_references(catalog: Path, kind: str) -> None:
    file = f"taxonomy/{kind}.yaml"
    data = yaml.safe_load((catalog / file).read_text())
    if kind == "tracks":
        data[kind][0]["topics"][0]["topic_id"] = "missing"
    else:
        data[kind][0]["topic_id"] = "missing"
    write_yaml(catalog, file, data)
    with pytest.raises(ContentValidationError, match="unknown_.*_topic"):
        build_content_index(catalog)


@pytest.mark.parametrize("dependency", ["missing", "js-async-await"])
def test_concept_prerequisites_resolve_without_cycles(catalog: Path, dependency: str) -> None:
    data = yaml.safe_load((catalog / "taxonomy/concepts.yaml").read_text())
    data["concepts"][1]["prerequisites"] = [dependency]
    write_yaml(catalog, "taxonomy/concepts.yaml", data)
    with pytest.raises(
        ContentValidationError, match="unknown_concept_prerequisite|prerequisite_cycle"
    ):
        build_content_index(catalog)


def test_direct_alias_lookup_and_canonical_prerequisite(catalog: Path) -> None:
    add_retired_alias(catalog)
    update_card(catalog, AWAIT, prerequisites=[RETIRED])
    path = card_path(catalog, AWAIT)
    path.write_text(path.read_text() + f"\n[Prior question](question:{RETIRED})\n")
    repository = FileContentRepository(build_content_index(catalog))
    assert repository.get_published_question(RETIRED) is repository.get_published_question(PROMISE)
    question = repository.get_published_question(AWAIT)
    assert question is not None and question.prerequisites == (PROMISE,)
    assert RETIRED not in repository.index.by_id


@pytest.mark.parametrize(
    ("source", "target", "code"),
    [
        ("missing", PROMISE, "unknown_alias_question"),
        (RETIRED, "missing", "unknown_alias_question"),
        (AWAIT, PROMISE, "alias_source_not_archived"),
        (RETIRED, RETIRED, "invalid_taxonomy_schema"),
    ],
)
def test_invalid_alias_endpoints(catalog: Path, source: str, target: str, code: str) -> None:
    add_retired_alias(catalog)
    write_yaml(catalog, "aliases.yaml", {"aliases": [{"from_id": source, "to_id": target}]})
    with pytest.raises(ContentValidationError, match=code):
        build_content_index(catalog)


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_alias_target_must_be_published(catalog: Path, status: str) -> None:
    add_retired_alias(catalog)
    update_card(catalog, PROMISE, status=status)
    with pytest.raises(ContentValidationError, match="alias_target_not_published"):
        build_content_index(catalog)


@pytest.mark.parametrize("cycle", [False, True])
def test_alias_chains_and_cycles_fail(catalog: Path, cycle: bool) -> None:
    add_retired_alias(catalog)
    write_yaml(
        catalog,
        "aliases.yaml",
        {
            "aliases": [
                {"from_id": RETIRED, "to_id": PROMISE},
                {"from_id": PROMISE, "to_id": RETIRED if cycle else AWAIT},
            ]
        },
    )
    with pytest.raises(ContentValidationError, match="alias_chain_or_cycle"):
        build_content_index(catalog)


def test_alias_resolution_cannot_create_prerequisite_cycle(catalog: Path) -> None:
    add_retired_alias(catalog)
    update_card(catalog, PROMISE, prerequisites=[RETIRED])
    with pytest.raises(ContentValidationError, match="prerequisite_cycle"):
        build_content_index(catalog)


def test_alias_and_canonical_prerequisites_cannot_repeat(catalog: Path) -> None:
    add_retired_alias(catalog)
    update_card(catalog, AWAIT, prerequisites=[RETIRED, PROMISE])
    with pytest.raises(ContentValidationError, match="duplicate_resolved_prerequisite"):
        build_content_index(catalog)


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_published_prerequisites_must_be_available(catalog: Path, status: str) -> None:
    update_card(catalog, PROMISE, status=status)
    with pytest.raises(ContentValidationError, match="unpublished_question_reference"):
        build_content_index(catalog)


@pytest.mark.parametrize("target", ["missing", AWAIT])
def test_broken_or_unpublished_markdown_cross_reference(catalog: Path, target: str) -> None:
    update_card(catalog, AWAIT, status="review")
    path = card_path(catalog, PROMISE)
    path.write_text(path.read_text() + f"\n[Question](question:{target})\n")
    with pytest.raises(
        ContentValidationError, match="unknown_question_reference|unpublished_question"
    ):
        build_content_index(catalog)


@pytest.mark.parametrize("name", ["aliases.yaml", "taxonomy/topics.yaml", "questions"])
def test_missing_catalog_inputs_fail(catalog: Path, name: str) -> None:
    (catalog / name).rename(catalog / "removed-for-test")
    with pytest.raises(ContentValidationError, match="missing_or_unsafe"):
        build_content_index(catalog)


@pytest.mark.parametrize("kind", ["card", "directory", "taxonomy", "aliases"])
def test_symlinks_are_rejected(catalog: Path, tmp_path: Path, kind: str) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    if kind == "card":
        (catalog / "questions" / "linked.md").symlink_to(card_path(catalog, PROMISE))
    elif kind == "directory":
        (catalog / "questions" / "linked-directory").symlink_to(outside, target_is_directory=True)
    elif kind == "taxonomy":
        (catalog / "taxonomy").rename(outside / "taxonomy")
        (catalog / "taxonomy").symlink_to(outside / "taxonomy", target_is_directory=True)
    else:
        (catalog / "aliases.yaml").rename(outside / "aliases.yaml")
        (catalog / "aliases.yaml").symlink_to(outside / "aliases.yaml")
    with pytest.raises(ContentValidationError, match="unsafe|symlink"):
        build_content_index(catalog)


def test_invalid_utf8_is_a_controlled_error(catalog: Path) -> None:
    card_path(catalog, PROMISE).write_bytes(b"\xff")
    with pytest.raises(ContentValidationError, match="unreadable_utf8_file"):
        build_content_index(catalog)


@pytest.mark.parametrize("script", ["lint_content.py", "build_content_index.py"])
def test_cli_success_determinism_and_nonzero_failure(catalog: Path, script: str) -> None:
    command = [sys.executable, str(ROOT / "scripts" / script), "--content-dir", str(catalog)]
    first = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    second = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    assert first.returncode == second.returncode == 0
    assert first.stderr == second.stderr == ""
    assert first.stdout == second.stdout
    if script == "build_content_index.py":
        manifest = json.loads(first.stdout)
        assert manifest["byId"] == [EVENT, PROMISE, AWAIT]
        assert manifest["publishedCards"] == 3
    update_card(catalog, PROMISE, priority="sensitive-invalid-value")
    failed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    assert failed.returncode == 1
    assert "content_invalid" in failed.stderr
    assert not failed.stdout
    assert "sensitive-invalid-value" not in failed.stderr
    assert "Traceback" not in failed.stderr


def test_startup_builds_once_and_health_does_not_reload(catalog: Path) -> None:
    with patch("app.composition.build_content_index", wraps=build_content_index) as build:
        app = create_app(Settings(content_dir=catalog))
        assert build.call_count == 0  # OpenAPI generation does not touch content.
        with TestClient(app) as client:
            assert build.call_count == 1
            repository = app.state.content_repository
            update_card(catalog, PROMISE, priority="invalid")
            assert client.get("/healthz").status_code == 200
            assert client.get("/healthz").status_code == 200
            assert repository.get_published_question(PROMISE) is not None
            assert build.call_count == 1
        assert not hasattr(app.state, "content_repository")
        with pytest.raises(RuntimeError, match="content_invalid"), TestClient(app):
            pass
        assert not hasattr(app.state, "content_repository")


def test_invalid_startup_fails_without_sensitive_diagnostics(catalog: Path) -> None:
    update_card(catalog, PROMISE, priority="sensitive-invalid-value")
    result = subprocess.run(
        [sys.executable, "-m", "app"],
        env={**os.environ, "PYTHONPATH": str(ROOT), "CONTENT_DIR": str(catalog)},
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode != 0
    assert "content_invalid" in result.stderr
    assert "sensitive-invalid-value" not in result.stderr
    assert str(catalog) not in result.stderr
    assert "Traceback" not in result.stderr
