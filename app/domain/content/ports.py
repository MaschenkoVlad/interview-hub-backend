"""Read-only content boundary; no path-based lookup or framework dependencies."""

from typing import Protocol

from app.domain.content.entities import Concept, Question, Topic, Track


class ContentRepository(Protocol):
    def get_published_question(self, question_id: str) -> Question | None:
        """Resolve an ID/direct alias; return None for unknown or unavailable cards."""
        ...

    def list_questions(
        self, topic_id: str | None = None, *, track_id: str | None = None
    ) -> tuple[Question, ...]:
        """Return published cards sorted by ID, intersecting optional filters.

        Unknown filter IDs return an empty tuple. Reads have no I/O or side effects.
        """
        ...

    def list_tracks(self) -> tuple[Track, ...]: ...

    def list_topics(self) -> tuple[Topic, ...]: ...

    def list_concepts(self) -> tuple[Concept, ...]: ...
