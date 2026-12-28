"""Cross-file content invariants; no I/O and no automatic publication."""

from collections import deque
from collections.abc import Mapping

from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.loader import LoadedContent
from app.infrastructure.content.schemas import PublicationStatus


def _acyclic(graph: Mapping[str, tuple[str, ...]], source: str) -> None:
    # Iterative topological traversal also supports catalogs deeper than Python's
    # recursion limit. References have already been checked before this call.
    incoming = dict.fromkeys(graph, 0)
    for dependencies in graph.values():
        for dependency in dependencies:
            incoming[dependency] += 1
    ready = deque(node for node, count in incoming.items() if count == 0)
    visited = 0
    while ready:
        node = ready.popleft()
        visited += 1
        for dependency in graph[node]:
            incoming[dependency] -= 1
            if incoming[dependency] == 0:
                ready.append(dependency)
    if visited != len(graph):
        raise ContentValidationError("prerequisite_cycle", source)


def validate_references(content: LoadedContent) -> dict[str, str]:
    """Check all statuses, identity, taxonomy, aliases and dependency graphs.

    Published dependencies/links must resolve to public cards, optionally via a
    direct alias. Unpublished references may use any existing status. Returns the
    validated direct alias mapping or raises ContentValidationError, with no I/O.
    """
    topics = {topic.id: topic for topic in content.topics.topics}
    concepts = {concept.id: concept for concept in content.concepts.concepts}
    questions = {}
    slugs: set[str] = set()
    for parsed in content.questions:
        metadata = parsed.card.frontmatter
        if metadata.id in questions:
            raise ContentValidationError("duplicate_question_id", parsed.source)
        if metadata.slug in slugs:
            raise ContentValidationError("duplicate_question_slug", parsed.source)
        questions[metadata.id] = parsed
        slugs.add(metadata.slug)

    for track in content.tracks.tracks:
        if any(entry.topic_id not in topics for entry in track.topics):
            raise ContentValidationError("unknown_track_topic", "taxonomy/tracks.yaml")
    for concept in concepts.values():
        if concept.topic_id not in topics:
            raise ContentValidationError("unknown_concept_topic", "taxonomy/concepts.yaml")
        if any(dependency not in concepts for dependency in concept.prerequisites):
            raise ContentValidationError("unknown_concept_prerequisite", "taxonomy/concepts.yaml")
    _acyclic(
        {concept.id: tuple(concept.prerequisites) for concept in concepts.values()},
        "taxonomy/concepts.yaml",
    )

    aliases = {alias.from_id: alias.to_id for alias in content.aliases.aliases}
    for old_id, target in aliases.items():
        if target in aliases:
            raise ContentValidationError("alias_chain_or_cycle", "aliases.yaml")
        if old_id not in questions or target not in questions:
            raise ContentValidationError("unknown_alias_question", "aliases.yaml")
        if questions[old_id].card.frontmatter.status != PublicationStatus.ARCHIVED:
            raise ContentValidationError("alias_source_not_archived", "aliases.yaml")
        if questions[target].card.frontmatter.status != PublicationStatus.PUBLISHED:
            raise ContentValidationError("alias_target_not_published", "aliases.yaml")

    for parsed in questions.values():
        metadata = parsed.card.frontmatter
        if metadata.topic_id not in topics:
            raise ContentValidationError("unknown_question_topic", parsed.source)
        if metadata.concept_id not in concepts:
            raise ContentValidationError("unknown_question_concept", parsed.source)
        if concepts[metadata.concept_id].topic_id != metadata.topic_id:
            raise ContentValidationError("question_concept_topic_mismatch", parsed.source)
        for reference in (*metadata.prerequisites, *parsed.question_references):
            if reference not in questions:
                raise ContentValidationError("unknown_question_reference", parsed.source)
            canonical = aliases.get(reference, reference)
            if (
                metadata.status == PublicationStatus.PUBLISHED
                and questions[canonical].card.frontmatter.status != PublicationStatus.PUBLISHED
            ):
                raise ContentValidationError("unpublished_question_reference", parsed.source)
        resolved = [aliases.get(reference, reference) for reference in metadata.prerequisites]
        if len(set(resolved)) != len(resolved):
            raise ContentValidationError("duplicate_resolved_prerequisite", parsed.source)

    _acyclic(
        {key: tuple(parsed.card.frontmatter.prerequisites) for key, parsed in questions.items()},
        "questions",
    )
    # Resolving an alias can create a cycle absent from the original ID graph.
    # Alias sources retain their historical metadata but are not canonical nodes.
    _acyclic(
        {
            key: tuple(aliases.get(ref, ref) for ref in parsed.card.frontmatter.prerequisites)
            for key, parsed in questions.items()
            if key not in aliases
        },
        "questions (resolved aliases)",
    )
    return aliases
