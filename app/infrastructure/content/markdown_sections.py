"""Parse inert Markdown sections with CommonMark tokens, preserving source slices."""

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.rules_inline.link import link
from markdown_it.rules_inline.state_inline import StateInline
from markdown_it.token import Token
from pydantic import TypeAdapter, ValidationError

from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.schemas import ContentId, SectionName, SourceReference

_CONTENT_ID = TypeAdapter(ContentId)


class _ValidationMarkdown(MarkdownIt):
    def validateLink(self, url: str) -> bool:
        # Expose unsafe destinations to our allowlist instead of treating them as text.
        return True


@dataclass(frozen=True)
class ParsedMarkdown:
    sections: dict[str, str]
    question_references: tuple[str, ...]


def _link_target(url: str, source: str) -> tuple[str, str]:
    if url.startswith("#"):
        return "fragment", unquote(url[1:])
    if url.startswith("question:"):
        try:
            return "question", _CONTENT_ID.validate_python(url[len("question:") :])
        except ValidationError:
            raise ContentValidationError("invalid_question_link", source) from None
    try:
        SourceReference(title="Markdown link", url=url)
    except (ValidationError, ValueError):
        raise ContentValidationError("invalid_link", source) from None
    return "external", url


def _heading_anchor(children: list[Token], used: set[str]) -> str:
    text = "".join(child.content for child in children if child.type in {"text", "code_inline"})
    base = re.sub(r"[^\w\s-]", "", text.lower())
    base = re.sub(r"\s", "-", base)
    anchor = base
    suffix = 0
    while anchor in used:
        suffix += 1
        anchor = f"{base}-{suffix}"
    used.add(anchor)
    return anchor


def _validate_fence(token: Token, lines: list[str], source: str) -> None:
    assert token.map is not None
    start, end = token.map
    marker = token.markup
    closing = rf" {{0,3}}{re.escape(marker[0])}{{{len(marker)},}}[ \t]*\n?"
    if end <= start + 1 or re.fullmatch(closing, lines[end - 1]) is None:
        raise ContentValidationError("unclosed_or_nested_fence", source, start + 1)
    language = token.info.strip()
    if (
        token.level != 0
        or not re.fullmatch(r"[A-Za-z0-9_+-]*", language)
        or language.lower() in {"run", "live", "playground"}
    ):
        raise ContentValidationError("unsupported_fence_directive", source, start + 1)


def _validate_inline(token: Token, source: str, links: list[tuple[str, str]]) -> None:
    plain = "".join(
        child.content
        if child.type == "text"
        else "\n"
        if child.type in {"softbreak", "hardbreak"}
        else "\0"
        for child in token.children or []
    )
    if re.search(r"(?m:^\s*(?:import|export)\s)", plain):
        raise ContentValidationError("html_or_mdx_forbidden", source)
    for child in token.children or []:
        if child.type in {"html_inline", "image"}:
            raise ContentValidationError("html_or_embed_forbidden", source)
        if child.type == "link_open":
            links.append(_link_target(str(child.attrGet("href") or ""), source))
        # MDX is deliberately not enabled. Reserve these constructs so a later
        # renderer cannot reinterpret source that passed the content build.
        if child.type == "text" and re.search(r"[{}]|<[/!A-Za-z>]", child.content):
            raise ContentValidationError("html_or_mdx_forbidden", source)


def parse_markdown(body: str, source: str) -> ParsedMarkdown:
    """Validate sections, fences, HTML/MDX and local link syntax without rendering.

    Returns verbatim LF-normalized section bodies and question cross-references;
    same-card fragments resolve here, question IDs resolve in the catalog builder.
    Raises ContentValidationError on unsupported syntax. Never fetches links.
    """
    parser = _ValidationMarkdown("commonmark")

    # CommonMark normally leaves dangerous links as text. Parse every destination
    # so our stricter allowlist can reject it explicitly; never render these tokens.
    def strict_link(state: StateInline, silent: bool) -> bool:
        if link(state, silent):
            return True
        if state.src[state.pos] != "[":
            return False
        end = state.md.helpers.parseLinkLabel(state, state.pos, True)
        if end >= 0 and end + 1 < state.posMax and state.src[end + 1] in "([":
            raise ContentValidationError("unresolved_or_malformed_link", source)
        return False

    parser.inline.ruler.at("link", strict_link)
    environment: dict[str, Any] = {}
    tokens = parser.parse(body, environment)
    lines = body.splitlines(keepends=True)
    boundaries: list[tuple[str, int]] = []
    anchors: set[str] = set()
    links: list[tuple[str, str]] = []
    section_names: set[str] = set()

    for position, token in enumerate(tokens):
        if token.type in {"html_block", "code_block"}:
            raise ContentValidationError("html_or_indented_code_forbidden", source)
        if token.type == "fence":
            _validate_fence(token, lines, source)
        if token.type == "inline":
            _validate_inline(token, source, links)
        if token.type != "heading_open":
            continue
        assert token.map is not None
        line_number = token.map[0]
        raw_heading = lines[line_number].rstrip("\n")
        if token.tag == "h1" or token.markup[0] != "#" or re.search(r"\s#+\s*$", raw_heading):
            raise ContentValidationError("unsupported_heading", source, line_number + 1)
        if token.tag == "h2":
            match = re.fullmatch(r"##[ \t]+(.+?)[ \t]*", raw_heading)
            if token.level != 0 or match is None:
                raise ContentValidationError("noncanonical_section", source, line_number + 1)
            name = match[1]
            if name not in SectionName:
                raise ContentValidationError("unknown_section", source, line_number + 1)
            if name in section_names:
                raise ContentValidationError("duplicate_section", source, line_number + 1)
            section_names.add(name)
            boundaries.append((name, line_number))
        elif not boundaries:
            raise ContentValidationError("heading_before_section", source, line_number + 1)
        _heading_anchor(tokens[position + 1].children or [], anchors)

    first_section = boundaries[0][1] if boundaries else len(lines)
    if "".join(lines[:first_section]).strip():
        raise ContentValidationError("text_before_section", source)
    sections = {}
    for position, (name, start) in enumerate(boundaries):
        end = boundaries[position + 1][1] if position + 1 < len(boundaries) else len(lines)
        sections[name] = "".join(lines[start + 1 : end])

    # Validate definitions even if unused: unsafe destinations must not hide there.
    if environment.get("duplicate_refs"):
        raise ContentValidationError("duplicate_link_definition", source)
    for reference in environment.get("references", {}).values():
        links.append(_link_target(reference["href"], source))
    for kind, target in links:
        if kind == "fragment" and target not in anchors:
            raise ContentValidationError("unknown_heading_fragment", source)
    return ParsedMarkdown(
        sections=sections,
        question_references=tuple(target for kind, target in links if kind == "question"),
    )
