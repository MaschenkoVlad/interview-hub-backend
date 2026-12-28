"""Combine strict YAML, Markdown syntax checks and Pydantic file validation."""

from dataclasses import dataclass

from pydantic import ValidationError

from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.frontmatter_parser import split_frontmatter
from app.infrastructure.content.markdown_sections import parse_markdown
from app.infrastructure.content.schemas import QuestionCard


@dataclass(frozen=True)
class ParsedQuestion:
    source: str
    card: QuestionCard
    question_references: tuple[str, ...]


def parse_question(text: str, source: str = "question") -> ParsedQuestion:
    """Parse one card; report safe diagnostics, never execute code or perform I/O."""
    frontmatter, body = split_frontmatter(text, source)
    markdown = parse_markdown(body, source)
    try:
        card = QuestionCard.model_validate(
            {"frontmatter": frontmatter, "sections": markdown.sections}
        )
    except ValidationError as error:
        issue = error.errors(include_input=False, include_context=False, include_url=False)[0]
        location = ".".join(str(part) for part in issue["loc"])
        raise ContentValidationError(f"invalid_card.{location}.{issue['type']}", source) from None
    return ParsedQuestion(source, card, markdown.question_references)
