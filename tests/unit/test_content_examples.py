"""B-05 editorial corpus checks; examples are data and are never executed."""

from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from app.infrastructure.content.loader import load_content
from app.infrastructure.content.parser import parse_question
from app.infrastructure.content.references import validate_references
from app.infrastructure.content.schemas import PublicationStatus, QuestionCard, SectionName

CONTENT = Path(__file__).resolve().parents[2] / "content"
EXAMPLES = sorted((CONTENT / "questions").rglob("*.md"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda path: path.stem)
def test_cards_are_ready_for_human_review_but_not_published(path: Path) -> None:
    card = parse_question(path.read_text(encoding="utf-8"), path.name).card
    assert card.frontmatter.status == PublicationStatus.REVIEW
    assert card.frontmatter.source_references
    assert card.frontmatter.technology_version
    assert card.frontmatter.last_verified_at is not None
    assert card.frontmatter.last_verified_at <= date.today()
    assert not card.frontmatter.previously_difficult
    assert 2 <= card.frontmatter.estimated_minutes <= 3
    assert card.sections[SectionName.QUICK_ANSWER].strip()
    assert card.sections[SectionName.STANDARD_ANSWER].strip()
    assert "```javascript\n" in card.sections[SectionName.CODE_EXAMPLES]
    assert "// " in card.sections[SectionName.CODE_EXAMPLES]
    # Validate required publication fields without changing the file lifecycle.
    data = card.model_dump(mode="json")
    data["frontmatter"]["status"] = "published"
    QuestionCard.model_validate(data)


def test_corpus_size_taxonomy_and_exact_editorial_duplicates() -> None:
    content = load_content(CONTENT)
    validate_references(content)
    cards = [parsed.card for parsed in content.questions]
    assert 30 <= len(cards) <= 50
    assert {card.frontmatter.topic_id for card in cards} == {
        "javascript-event-loop",
        "javascript-promises",
    }
    # Identity collisions/cycles use production validation. Text checks catch
    # copied answers under new IDs; semantic near-duplicates need editorial review.
    for texts in (
        [card.frontmatter.title for card in cards],
        [card.sections[SectionName.QUICK_ANSWER] for card in cards],
        [card.sections[SectionName.STANDARD_ANSWER] for card in cards],
    ):
        counts = Counter(" ".join(text.casefold().split()) for text in texts)
        assert all(count == 1 for count in counts.values())
    assert all(
        {entry.topic_id for entry in track.topics} == {topic.id for topic in content.topics.topics}
        for track in content.tracks.tracks
    )
