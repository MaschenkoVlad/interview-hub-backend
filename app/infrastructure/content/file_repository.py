"""ContentRepository adapter: all filesystem work happens during construction."""

from dataclasses import dataclass

from app.domain.content.entities import Concept, Question, Topic, Track
from app.domain.content.ports import ContentRepository
from app.infrastructure.content.content_index import ContentIndex


@dataclass(frozen=True, slots=True)
class FileContentRepository(ContentRepository):
    index: ContentIndex

    def get_published_question(self, question_id: str) -> Question | None:
        """Resolve a direct alias in memory; unknown IDs (including paths) miss safely."""
        return self.index.by_id.get(self.index.aliases.get(question_id, question_id))

    def list_questions(
        self, topic_id: str | None = None, *, track_id: str | None = None
    ) -> tuple[Question, ...]:
        """Read the snapshot in ID order; intersect filters, with no I/O or mutation."""
        if track_id is not None:
            questions = self.index.by_track.get(track_id, ())
            if topic_id is not None:
                return tuple(question for question in questions if question.topic_id == topic_id)
            return questions
        if topic_id is not None:
            return self.index.by_topic.get(topic_id, ())
        return tuple(self.index.by_id.values())

    def list_tracks(self) -> tuple[Track, ...]:
        return self.index.tracks

    def list_topics(self) -> tuple[Topic, ...]:
        return self.index.topics

    def list_concepts(self) -> tuple[Concept, ...]:
        return self.index.concepts
