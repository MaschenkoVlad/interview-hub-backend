"""B-02 schema checks on YAML-decoded data; no production parser or network."""

from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.infrastructure.content.schemas import (
    AliasesFile,
    ConceptsFile,
    ContentSchema,
    QuestionCard,
    QuestionFrontmatter,
    SectionName,
    SourceReference,
    TopicsFile,
    TracksFile,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/content"


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture
def card_data() -> dict[str, Any]:
    return load_yaml(FIXTURES / "published-card.yaml")


def test_valid_card_preserves_sections_and_source_metadata(card_data: dict[str, Any]) -> None:
    card = QuestionCard.model_validate(card_data)
    assert card.frontmatter.last_verified_at == date(2026, 12, 21)
    assert card.frontmatter.source_references[0].title == "MDN: Promise"
    assert (
        str(card.frontmatter.source_references[0].url)
        == (card_data["frontmatter"]["source_references"][0]["url"])
    )
    assert card.sections == card_data["sections"]
    assert "### A detail" in card.sections[SectionName.STANDARD_ANSWER]
    assert "## This is code" in card.sections[SectionName.CODE_EXAMPLES]


@pytest.mark.parametrize(
    "field",
    [
        "id",
        "slug",
        "title",
        "topic_id",
        "concept_id",
        "difficulty",
        "priority",
        "estimated_minutes",
        "status",
        "content_revision",
    ],
)
def test_missing_core_frontmatter_is_rejected(card_data: dict[str, Any], field: str) -> None:
    del card_data["frontmatter"][field]
    with pytest.raises(ValidationError) as caught:
        QuestionCard.model_validate(card_data)
    assert any(issue["loc"] == ("frontmatter", field) for issue in caught.value.errors())


@pytest.mark.parametrize("case", load_yaml(FIXTURES / "invalid-frontmatter.yaml"))
def test_invalid_frontmatter_fixture(card_data: dict[str, Any], case: dict[str, Any]) -> None:
    card_data["frontmatter"][case["field"]] = case["value"]
    with pytest.raises(ValidationError) as caught:
        QuestionCard.model_validate(card_data)
    assert all(issue["loc"][0] == "frontmatter" for issue in caught.value.errors())


@pytest.mark.parametrize("difficulty", ["junior", "middle", "senior"])
@pytest.mark.parametrize("priority", ["core", "important", "optional"])
def test_allowed_levels_and_priorities(
    card_data: dict[str, Any], difficulty: str, priority: str
) -> None:
    card_data["frontmatter"].update(difficulty=difficulty, priority=priority)
    QuestionCard.model_validate(card_data)


def test_optional_metadata_defaults_are_independent(card_data: dict[str, Any]) -> None:
    data = card_data["frontmatter"]
    for key in (
        "tags",
        "prerequisites",
        "source_references",
        "technology_version",
        "last_verified_at",
        "previously_difficult",
    ):
        del data[key]
    first = QuestionFrontmatter.model_validate(data)
    second = QuestionFrontmatter.model_validate(data)
    assert first.tags == first.prerequisites == first.source_references == []
    assert first.technology_version is None
    assert first.last_verified_at is None
    assert first.previously_difficult is False
    first.tags.append("javascript")
    assert second.tags == []


@pytest.mark.parametrize("value", ["2026-12-21", date(2026, 12, 21), None])
def test_verification_date_formats(card_data: dict[str, Any], value: object) -> None:
    card_data["frontmatter"]["last_verified_at"] = value
    card = QuestionCard.model_validate(card_data)
    assert card.frontmatter.last_verified_at == (None if value is None else date(2026, 12, 21))


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_unpublished_cards_may_omit_answers(card_data: dict[str, Any], status: str) -> None:
    card_data["frontmatter"]["status"] = status
    del card_data["sections"]
    assert QuestionCard.model_validate(card_data).sections == {}


@pytest.mark.parametrize("section", ["Quick Answer", "Standard Answer"])
def test_published_cards_require_both_answers(card_data: dict[str, Any], section: str) -> None:
    del card_data["sections"][section]
    with pytest.raises(ValidationError, match=f"Published cards require {section}"):
        QuestionCard.model_validate(card_data)


@pytest.mark.parametrize("status", ["draft", "review", "published", "archived"])
@pytest.mark.parametrize("section", list(SectionName))
def test_present_sections_cannot_be_blank(
    card_data: dict[str, Any], status: str, section: SectionName
) -> None:
    card_data["frontmatter"]["status"] = status
    card_data["sections"][section] = " \n\t"
    with pytest.raises(ValidationError):
        QuestionCard.model_validate(card_data)


@pytest.mark.parametrize("section", ["Answer", "Quick answer", "References", "## Quick Answer"])
def test_unknown_sections_are_rejected(card_data: dict[str, Any], section: str) -> None:
    card_data["sections"][section] = "A nonblank body."
    with pytest.raises(ValidationError):
        QuestionCard.model_validate(card_data)


def test_all_supported_sections_are_accepted(card_data: dict[str, Any]) -> None:
    card_data["sections"] = {section.value: "Body." for section in SectionName}
    assert len(QuestionCard.model_validate(card_data).sections) == 6


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/plain,hello",
        "file:///tmp/source",
        "ftp://example.com/source",
        "../source.md",
        "//example.com/source",
        "https://user:password@example.com/source",
        "https://example.com/a b",
        " https://example.com/source",
        "https:example.com",
        "https:///example.com",
    ],
)
def test_source_urls_must_be_absolute_http_without_credentials(url: str) -> None:
    with pytest.raises(ValidationError):
        SourceReference.model_validate({"title": "A source", "url": url})


def test_source_reference_requires_title_and_rejects_unknown_metadata() -> None:
    for data in (
        {"url": "https://example.com/"},
        {"title": " ", "url": "https://example.com/"},
        {"title": "Source", "url": "https://example.com/", "private_chat": "not permitted"},
    ):
        with pytest.raises(ValidationError):
            SourceReference.model_validate(data)


TAXONOMY_FILES = [
    (TracksFile, "tracks"),
    (TopicsFile, "topics"),
    (ConceptsFile, "concepts"),
]


@pytest.mark.parametrize(("schema", "kind"), TAXONOMY_FILES)
def test_taxonomy_yaml_files(schema: type[ContentSchema], kind: str) -> None:
    data = load_yaml(ROOT / f"content/taxonomy/{kind}.yaml")
    parsed = schema.model_validate(data).model_dump()
    assert [entry["id"] for entry in parsed[kind]] == [entry["id"] for entry in data[kind]]


@pytest.mark.parametrize(("schema", "kind"), TAXONOMY_FILES)
@pytest.mark.parametrize("field", ["id", "slug"])
def test_taxonomy_duplicate_ids_and_slugs(
    schema: type[ContentSchema], kind: str, field: str
) -> None:
    data = load_yaml(ROOT / f"content/taxonomy/{kind}.yaml")
    data[kind][1][field] = data[kind][0][field]
    with pytest.raises(ValidationError, match=f"Duplicate {field}"):
        schema.model_validate(data)


@pytest.mark.parametrize(("schema", "kind"), TAXONOMY_FILES)
def test_taxonomy_unknown_fields_and_missing_root(schema: type[ContentSchema], kind: str) -> None:
    with pytest.raises(ValidationError):
        schema.model_validate({})
    data = load_yaml(ROOT / f"content/taxonomy/{kind}.yaml")
    data[kind][0]["unknown_field"] = "not part of the schema"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        schema.model_validate(data)
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        schema.model_validate({kind: [], "unknown_root": []})


@pytest.mark.parametrize("weight", [0, -1, 1.5, True, "3"])
def test_track_weights_are_positive_integers(weight: object) -> None:
    data = load_yaml(ROOT / "content/taxonomy/tracks.yaml")
    data["tracks"][0]["topics"][0]["weight"] = weight
    with pytest.raises(ValidationError):
        TracksFile.model_validate(data)


def test_duplicate_track_topic_membership() -> None:
    data = load_yaml(ROOT / "content/taxonomy/tracks.yaml")
    data["tracks"][0]["topics"].append(deepcopy(data["tracks"][0]["topics"][0]))
    with pytest.raises(ValidationError, match="Duplicate track topic_id"):
        TracksFile.model_validate(data)


@pytest.mark.parametrize("prerequisites", [["js-task-queues"], ["js-other", "js-other"]])
def test_invalid_concept_prerequisites(prerequisites: list[str]) -> None:
    data = load_yaml(ROOT / "content/taxonomy/concepts.yaml")
    data["concepts"][0]["prerequisites"] = prerequisites
    with pytest.raises(ValidationError):
        ConceptsFile.model_validate(data)


def test_aliases_allow_many_sources_to_one_target_and_empty_catalog() -> None:
    aliases = AliasesFile.model_validate(load_yaml(FIXTURES / "aliases.yaml")).aliases
    assert len(aliases) == 2
    assert aliases[0].to_id == aliases[1].to_id
    assert AliasesFile.model_validate(load_yaml(ROOT / "content/aliases.yaml")).aliases == []


def test_alias_sources_must_be_unique() -> None:
    data = load_yaml(FIXTURES / "aliases.yaml")
    data["aliases"][1]["from_id"] = data["aliases"][0]["from_id"]
    with pytest.raises(ValidationError, match="Duplicate alias from_id"):
        AliasesFile.model_validate(data)


@pytest.mark.parametrize(
    "alias",
    [
        {"from_id": "js-old", "to_id": "js-old"},
        {"from_id": "../old", "to_id": "js-new"},
        {"from_id": "js-old"},
        {"from_id": "js-old", "to_id": "js-new", "reason": "unsupported field"},
    ],
)
def test_invalid_alias_records(alias: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        AliasesFile.model_validate({"aliases": [alias]})
