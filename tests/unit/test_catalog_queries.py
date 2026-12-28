"""Application behavior against a fake domain port, without framework or file I/O."""

from dataclasses import dataclass, field

import pytest

from app.application.content.catalog import CatalogNotFound, CatalogQueries, Pagination
from app.domain.content.entities import Concept, Question, Topic, Track, TrackTopic


def question(id: str, topic: str, difficulty: str, priority: str) -> Question:
    return Question(
        id=id,
        slug=id,
        title=id,
        topic_id=topic,
        concept_id="concept",
        difficulty=difficulty,
        priority=priority,
        estimated_minutes=3,
        content_revision=1,
        tags=(),
        prerequisites=(),
        source_references=(),
        technology_version=None,
        last_verified_at=None,
        previously_difficult=False,
        sections={"Quick Answer": "Quick", "Standard Answer": "Standard"},
    )


@dataclass
class FakeContentRepository:
    questions: tuple[Question, ...] = (
        question("q-c", "topic-b", "middle", "core"),
        question("q-b", "topic-a", "senior", "optional"),
        question("q-a", "topic-a", "middle", "core"),
    )
    calls: list[str] = field(default_factory=list)

    def get_published_question(self, question_id: str) -> Question | None:
        canonical = "q-a" if question_id == "retired" else question_id
        return next((q for q in self.questions if q.id == canonical), None)

    def list_questions(
        self, topic_id: str | None = None, *, track_id: str | None = None
    ) -> tuple[Question, ...]:
        self.calls.append("list_questions")
        return tuple(q for q in self.questions if topic_id is None or q.topic_id == topic_id)

    def list_tracks(self) -> tuple[Track, ...]:
        self.calls.append("list_tracks")
        return (
            Track("track-b", "b", "B", None, ()),
            Track("track-a", "a", "A", None, (TrackTopic("topic-a", 2),)),
        )

    def list_topics(self) -> tuple[Topic, ...]:
        return (
            Topic("topic-b", "b", "B", None),
            Topic("topic-a", "a", "A", None),
            Topic("topic-empty", "empty", "Empty", None),
        )

    def list_concepts(self) -> tuple[Concept, ...]:
        return (
            Concept("concept-b", "b", "B", None, "topic-b", ()),
            Concept("concept-a", "a", "A", None, "topic-a", ()),
        )


def test_filters_apply_before_pagination_with_stable_order_and_filtered_total() -> None:
    service = CatalogQueries(FakeContentRepository())
    page = service.list_questions(Pagination(1, 1), difficulty="middle", priority="core")
    assert [q.id for q in page.items] == ["q-c"]
    assert (page.total, page.offset, page.limit) == (2, 1, 1)
    page = service.list_questions(Pagination(), topic="topic-a", priority="core")
    assert [q.id for q in page.items] == ["q-a"]
    assert page.total == 1


def test_unknown_filters_empty_results_and_offset_past_end() -> None:
    service = CatalogQueries(FakeContentRepository())
    assert service.list_questions(Pagination(), topic="missing").total == 0
    assert service.list_questions(Pagination(), topic="topic-a", difficulty="junior").items == ()
    page = service.list_questions(Pagination(99, 100))
    assert page.items == () and page.total == 3
    empty = CatalogQueries(FakeContentRepository(questions=())).list_questions(Pagination())
    assert empty.items == () and empty.total == 0


def test_topic_filter_intersection_and_empty_taxonomy_without_n_plus_one() -> None:
    repository = FakeContentRepository()
    service = CatalogQueries(repository)
    page = service.list_topics(Pagination(), track="track-a", priority="core")
    assert [t.id for t in page.items] == ["topic-a"]
    assert repository.calls == ["list_tracks", "list_questions"]
    assert service.list_topics(Pagination(), track="missing").items == ()
    assert service.list_topics(Pagination(), track="track-b").items == ()
    assert [t.id for t in service.list_topics(Pagination()).items] == [
        "topic-a",
        "topic-b",
        "topic-empty",
    ]
    assert service.list_topics(Pagination(1, 1), priority="core").items[0].id == "topic-b"


def test_track_order_pagination_and_topic_slug_lookup() -> None:
    service = CatalogQueries(FakeContentRepository())
    page = service.list_tracks(Pagination(1, 1))
    assert [t.id for t in page.items] == ["track-b"]
    assert page.total == 2
    topic = service.get_topic("a")
    assert topic.topic.id == "topic-a"
    assert [c.id for c in topic.concepts] == ["concept-a"]
    assert service.get_topic("empty").concepts == ()
    with pytest.raises(CatalogNotFound):
        service.get_topic("topic-a")  # The ID is not this topic's slug.


def test_question_lookup_delegates_alias_resolution_and_missing_is_domain_error() -> None:
    service = CatalogQueries(FakeContentRepository())
    assert service.get_question("retired").id == "q-a"
    with pytest.raises(CatalogNotFound):
        service.get_question("unknown")


@pytest.mark.parametrize(("offset", "limit"), [(-1, 20), (0, 0), (0, 101)])
def test_application_pagination_rejects_out_of_bounds_without_http(offset: int, limit: int) -> None:
    with pytest.raises(ValueError):
        Pagination(offset, limit)
