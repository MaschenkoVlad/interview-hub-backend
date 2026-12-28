"""Build a deterministic, immutable snapshot after every file passes validation."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from app.domain.content.entities import Concept, Question, SourceReference, Topic, Track, TrackTopic
from app.infrastructure.content.loader import load_content
from app.infrastructure.content.references import validate_references
from app.infrastructure.content.schemas import PublicationStatus, QuestionCard


@dataclass(frozen=True, slots=True)
class ContentIndex:
    by_id: Mapping[str, Question]
    by_topic: Mapping[str, tuple[Question, ...]]
    by_track: Mapping[str, tuple[Question, ...]]
    tracks: tuple[Track, ...]
    topics: tuple[Topic, ...]
    concepts: tuple[Concept, ...]
    aliases: Mapping[str, str]
    total_cards: int

    def __post_init__(self) -> None:
        for name in ("by_id", "by_topic", "by_track", "aliases"):
            object.__setattr__(self, name, MappingProxyType(dict(getattr(self, name))))


def _question(card: QuestionCard, aliases: Mapping[str, str]) -> Question:
    metadata = card.frontmatter
    return Question(
        id=metadata.id,
        slug=metadata.slug,
        title=metadata.title,
        topic_id=metadata.topic_id,
        concept_id=metadata.concept_id,
        difficulty=metadata.difficulty.value,
        priority=metadata.priority.value,
        estimated_minutes=metadata.estimated_minutes,
        content_revision=metadata.content_revision,
        tags=tuple(metadata.tags),
        prerequisites=tuple(aliases.get(ref, ref) for ref in metadata.prerequisites),
        source_references=tuple(
            SourceReference(source.title, str(source.url)) for source in metadata.source_references
        ),
        technology_version=metadata.technology_version,
        last_verified_at=metadata.last_verified_at,
        previously_difficult=metadata.previously_difficult,
        sections={name.value: body for name, body in card.sections.items()},
    )


def build_content_index(root: Path) -> ContentIndex:
    """Scan trusted root once, validate all files, and return only public cards.

    Raises ContentValidationError for invalid/missing content. No partial snapshot
    escapes on failure. Sorting uses immutable IDs, never file paths or titles.
    There are no network calls or writes, and no external-link availability check.
    """
    content = load_content(root)
    aliases = validate_references(content)
    questions = sorted(
        (
            _question(parsed.card, aliases)
            for parsed in content.questions
            if parsed.card.frontmatter.status == PublicationStatus.PUBLISHED
        ),
        key=lambda question: question.id,
    )
    topics = tuple(
        Topic(topic.id, topic.slug, topic.title, topic.description)
        for topic in sorted(content.topics.topics, key=lambda topic: topic.id)
    )
    tracks = tuple(
        Track(
            track.id,
            track.slug,
            track.title,
            track.description,
            tuple(TrackTopic(entry.topic_id, entry.weight) for entry in track.topics),
        )
        for track in sorted(content.tracks.tracks, key=lambda track: track.id)
    )
    concepts = tuple(
        Concept(
            concept.id,
            concept.slug,
            concept.title,
            concept.description,
            concept.topic_id,
            tuple(concept.prerequisites),
        )
        for concept in sorted(content.concepts.concepts, key=lambda concept: concept.id)
    )
    by_topic: dict[str, list[Question]] = {topic.id: [] for topic in topics}
    for question in questions:
        by_topic[question.topic_id].append(question)
    by_track = {
        track.id: tuple(
            sorted(
                (question for topic in track.topics for question in by_topic[topic.topic_id]),
                key=lambda question: question.id,
            )
        )
        for track in tracks
    }
    return ContentIndex(
        by_id={question.id: question for question in questions},
        by_topic={key: tuple(values) for key, values in by_topic.items()},
        by_track=by_track,
        tracks=tracks,
        topics=topics,
        concepts=concepts,
        aliases=aliases,
        total_cards=len(content.questions),
    )
