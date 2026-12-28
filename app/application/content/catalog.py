"""Catalog queries; no transport, filesystem or database dependencies."""

from dataclasses import dataclass

from app.domain.content.entities import Concept, Question, Topic, Track
from app.domain.content.ports import ContentRepository

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


class CatalogNotFound(Exception):
    """The requested public question or topic does not exist."""


@dataclass(frozen=True, slots=True)
class Pagination:
    offset: int = 0
    limit: int = DEFAULT_LIMIT

    def __post_init__(self) -> None:
        if self.offset < 0 or not 1 <= self.limit <= MAX_LIMIT:
            raise ValueError("Invalid catalog pagination")


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: tuple[T, ...]
    total: int
    offset: int
    limit: int


@dataclass(frozen=True, slots=True)
class TopicDetails:
    topic: Topic
    concepts: tuple[Concept, ...]


def _page[T](items: tuple[T, ...], pagination: Pagination) -> Page[T]:
    return Page(
        items[pagination.offset : pagination.offset + pagination.limit],
        len(items),
        pagination.offset,
        pagination.limit,
    )


@dataclass(frozen=True, slots=True)
class CatalogQueries:
    """Read a validated public snapshot through ContentRepository.

    Filters intersect before pagination; ordering is always ascending immutable ID.
    Unknown filters and offsets beyond the result return empty pages. Detail misses
    raise CatalogNotFound. Methods never mutate content or perform direct I/O.
    """

    repository: ContentRepository

    def list_tracks(self, pagination: Pagination) -> Page[Track]:
        """Return a bounded page of role tracks, including tracks without cards."""
        return _page(tuple(sorted(self.repository.list_tracks(), key=lambda t: t.id)), pagination)

    def list_topics(
        self, pagination: Pagination, *, track: str | None = None, priority: str | None = None
    ) -> Page[Topic]:
        """Filter by track ID and presence of a published question of that priority.

        Taxonomy has no priority field; it is the question's editorial priority,
        not a track's numeric topic weight. Without priority, empty topics remain.
        """
        topics = self.repository.list_topics()
        if track is not None:
            topic_ids = {
                entry.topic_id
                for candidate in self.repository.list_tracks()
                if candidate.id == track
                for entry in candidate.topics
            }
            topics = tuple(topic for topic in topics if topic.id in topic_ids)
        if priority is not None:
            matching = {
                question.topic_id
                for question in self.repository.list_questions()
                if question.priority == priority
            }
            topics = tuple(topic for topic in topics if topic.id in matching)
        return _page(tuple(sorted(topics, key=lambda t: t.id)), pagination)

    def get_topic(self, slug: str) -> TopicDetails:
        """Look up a taxonomy slug and its concepts, including an empty topic."""
        topic = next((topic for topic in self.repository.list_topics() if topic.slug == slug), None)
        if topic is None:
            raise CatalogNotFound
        concepts = tuple(
            sorted(
                (
                    concept
                    for concept in self.repository.list_concepts()
                    if concept.topic_id == topic.id
                ),
                key=lambda concept: concept.id,
            )
        )
        return TopicDetails(topic, concepts)

    def list_questions(
        self,
        pagination: Pagination,
        *,
        topic: str | None = None,
        difficulty: str | None = None,
        priority: str | None = None,
    ) -> Page[Question]:
        """Filter published cards by topic ID, difficulty and priority, then page."""
        questions = tuple(
            sorted(
                (
                    question
                    for question in self.repository.list_questions(topic)
                    if (difficulty is None or question.difficulty == difficulty)
                    and (priority is None or question.priority == priority)
                ),
                key=lambda question: question.id,
            )
        )
        return _page(questions, pagination)

    def get_question(self, question_id: str) -> Question:
        """Resolve an ID/direct alias to the canonical published card or fail."""
        question = self.repository.get_published_question(question_id)
        if question is None:
            raise CatalogNotFound
        return question
