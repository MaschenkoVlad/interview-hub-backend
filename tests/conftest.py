"""All tests use isolated configuration and never connect to a user's database."""

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
PILOT_IDS = {"js-event-loop-001", "js-promises-001", "js-promises-002"}
PILOT_CONCEPTS = {"js-task-queues", "js-promise-execution", "js-async-await"}


@pytest.fixture
def pilot_catalog(tmp_path: Path) -> Path:
    """Keep parser/HTTP scenarios small while the canonical editorial corpus grows."""
    source = ROOT / "content"
    root = tmp_path / "content"
    shutil.copytree(source / "taxonomy", root / "taxonomy")
    shutil.copy2(source / "aliases.yaml", root / "aliases.yaml")
    for path in (source / "questions").rglob("*.md"):
        if path.stem in PILOT_IDS:
            target = root / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    concepts_file = root / "taxonomy/concepts.yaml"
    data = yaml.safe_load(concepts_file.read_text(encoding="utf-8"))
    data["concepts"] = [c for c in data["concepts"] if c["id"] in PILOT_CONCEPTS]
    concepts_file.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)
        monkeypatch.delenv(field.lower(), raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def app() -> FastAPI:
    return create_app(Settings(app_env="test"))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def public_catalog(pilot_catalog: Path) -> Path:
    root = pilot_catalog
    variants = {
        "js-event-loop-001": ("middle", "core"),
        "js-promises-001": ("junior", "important"),
        "js-promises-002": ("senior", "optional"),
    }
    for path in (root / "questions").rglob("*.md"):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        data = yaml.safe_load(header)
        data["status"] = "published"
        data["difficulty"], data["priority"] = variants[data["id"]]
        path.write_text("---\n" + yaml.safe_dump(data) + "---" + body, encoding="utf-8")
    for status in ("draft", "review", "archived"):
        data = {
            "id": f"hidden-{status}",
            "slug": f"hidden-{status}",
            "title": "PRIVATE CARD TEXT",
            "topic_id": "javascript-promises",
            "concept_id": "js-promise-execution",
            "difficulty": "senior",
            "priority": "core",
            "estimated_minutes": 1,
            "content_revision": 1,
            "status": status,
        }
        (root / "questions" / f"hidden-{status}.md").write_text(
            "---\n" + yaml.safe_dump(data) + "---\n", encoding="utf-8"
        )
    retired = dict(data, id="retired-promise", slug="retired-promise", status="archived")
    (root / "questions/retired.md").write_text(
        "---\n" + yaml.safe_dump(retired) + "---\n", encoding="utf-8"
    )
    (root / "aliases.yaml").write_text(
        "aliases:\n  - from_id: retired-promise\n    to_id: js-promises-001\n", encoding="utf-8"
    )
    return root


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
