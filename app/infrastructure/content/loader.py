"""Filesystem boundary for a trusted, operator-selected content directory."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.frontmatter_parser import load_yaml
from app.infrastructure.content.parser import ParsedQuestion, parse_question
from app.infrastructure.content.schemas import AliasesFile, ConceptsFile, TopicsFile, TracksFile


@dataclass(frozen=True)
class LoadedContent:
    tracks: TracksFile
    topics: TopicsFile
    concepts: ConceptsFile
    aliases: AliasesFile
    questions: tuple[ParsedQuestion, ...]


def _read(path: Path, source: str) -> str:
    if path.is_symlink() or not path.is_file():
        raise ContentValidationError("missing_or_unsafe_file", source)
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise ContentValidationError("unreadable_utf8_file", source) from None


def _yaml_file[T: BaseModel](root: Path, name: str, schema: type[T]) -> T:
    decoded = load_yaml(_read(root / name, name), name)
    try:
        return schema.model_validate(decoded)
    except ValidationError:
        raise ContentValidationError("invalid_taxonomy_schema", name) from None


def _scan_error(error: OSError) -> None:
    raise ContentValidationError("unreadable_directory", "questions") from None


def load_content(root: Path) -> LoadedContent:
    """Read a complete catalog exactly once; fail closed on missing files/symlinks.

    Paths originate from configuration/CLI, never IDs or HTTP parameters. Returns
    private file models; callers must validate references before making an index.
    """
    for name in (".", "taxonomy", "questions"):
        directory = root / name
        if directory.is_symlink() or not directory.is_dir():
            raise ContentValidationError("missing_or_unsafe_directory", name)
    tracks = _yaml_file(root, "taxonomy/tracks.yaml", TracksFile)
    topics = _yaml_file(root, "taxonomy/topics.yaml", TopicsFile)
    concepts = _yaml_file(root, "taxonomy/concepts.yaml", ConceptsFile)
    aliases = _yaml_file(root, "aliases.yaml", AliasesFile)

    paths: list[Path] = []
    for directory, directories, files in (root / "questions").walk(on_error=_scan_error):
        for name in sorted(directories + files):
            path = directory / name
            if path.is_symlink():
                raise ContentValidationError("symlink_forbidden", path.relative_to(root).as_posix())
        paths.extend(directory / name for name in files if name.endswith(".md"))
    questions = tuple(
        parse_question(
            _read(path, path.relative_to(root).as_posix()), path.relative_to(root).as_posix()
        )
        for path in sorted(paths)
    )
    return LoadedContent(tracks, topics, concepts, aliases, questions)
