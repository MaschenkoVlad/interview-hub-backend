"""Production parser checks use synthetic content; no snippets or links execute."""

from datetime import date
from pathlib import Path

import pytest

from app.infrastructure.content.errors import ContentValidationError
from app.infrastructure.content.frontmatter_parser import load_yaml
from app.infrastructure.content.parser import parse_question

ROOT = Path(__file__).resolve().parents[2]
HEADER = """---
id: js-fixture-001
slug: synthetic-question
title: A synthetic parser question
topic_id: javascript-promises
concept_id: js-promise-execution
difficulty: middle
priority: core
estimated_minutes: 3
status: published
content_revision: 1
last_verified_at: 2026-12-21
source_references:
  - title: Example source
    url: https://example.com/reference#section
---
"""
BODY = "\n## Quick Answer\n\nA short answer.\n\n## Standard Answer\n\nA standard answer.\n"


def test_sections_and_source_metadata_survive_parsing() -> None:
    standard = "\n### A detail\n\n- Item with `inline()` code.\n- Another item.\n\n"
    code = '\n```javascript\nconst text = "## Quick Answer";\n## Not a section\n```\n'
    parsed = parse_question(HEADER + BODY + standard + "## Code Examples\n" + code)
    assert parsed.card.sections["Standard Answer"] == "\nA standard answer.\n" + standard
    assert parsed.card.sections["Code Examples"] == code
    assert parsed.card.frontmatter.last_verified_at == date(2026, 12, 21)
    assert parsed.card.frontmatter.source_references[0].title == "Example source"
    assert (
        str(parsed.card.frontmatter.source_references[0].url)
        == "https://example.com/reference#section"
    )


@pytest.mark.parametrize(
    "fence",
    [
        "```js\n## Quick Answer\n```\n",
        "~~~~text\n## Quick Answer\n~~~\n~~~~~\n",
        "   ```javascript\n## Unknown\n   ````\n",
        "````text\n```js\n## Quick Answer\n```\n````\n",
        "```html\n<script>alert(1)</script>\n<Component />\n```\n",
        "~~~\n[x](javascript:alert(1))\n{expression}\n~~~\n",
        "```\n## Quick Answer\n~~~\n```\n",
        "```\n## Quick Answer\n``` extra text\n```\n",
    ],
)
def test_fenced_content_is_literal(fence: str) -> None:
    parsed = parse_question(HEADER + BODY + "\n## Code Examples\n\n" + fence)
    assert parsed.card.sections["Code Examples"] == "\n" + fence
    assert len(parsed.card.sections) == 3


@pytest.mark.parametrize(
    "body",
    [
        "## Unknown\nBody\n",
        BODY + "## Quick Answer\nDuplicate\n",
        BODY + "# Title\n",
        BODY + "Nested setext\n---\n",
        BODY + "Nested setext\n===\n",
        BODY + "### Title ###\n",
        " ## Quick Answer\nText\n",
        "## Quick Answer ##\nText\n",
        "Introductory prose\n" + BODY,
        "### Nested first\n" + BODY,
        "> ## Quick Answer\n> Body\n",
        BODY + "\n```js\n## Fake\n",
        BODY + "\n````\n## Fake\n```\n",
        BODY + "\n~~~js\n## Fake\n```\n",
        BODY + "\n```js live\ntext\n```\n",
        BODY + "\n```live\ntext\n```\n",
        BODY + "\n```run\ntext\n```\n",
        BODY + "\n```playground\ntext\n```\n",
        BODY + "\n```{.javascript}\ntext\n```\n",
        BODY + "\n    indented code\n",
    ],
)
def test_unsupported_markdown_fails(body: str) -> None:
    with pytest.raises(ContentValidationError):
        parse_question(HEADER + body)


@pytest.mark.parametrize(
    "fragment",
    [
        '<script>alert("secret")</script>',
        "Text <b>bold</b>.",
        "<!-- hidden -->",
        '<iframe src="https://example.com" />',
        "<Component />",
        "<>fragment</>",
        "<Component value={value} />",
        "{expression}",
        "import Component from './component'",
        "import\nComponent\nfrom './component'",
        "export const value = 1",
        "![image](https://example.com/picture.png)",
        "![image][ref]\n\n[ref]: https://example.com/picture.png",
    ],
)
def test_html_mdx_and_embeds_are_rejected(fragment: str) -> None:
    with pytest.raises(ContentValidationError):
        parse_question(HEADER + BODY + "\n" + fragment + "\n")


def test_inert_inline_code_allows_html_mdx_and_link_examples() -> None:
    literal = "`<script>text</script>` and `{value}` and `[x](javascript:alert(1))`."
    parsed = parse_question(HEADER + BODY + literal)
    assert parsed.card.sections["Standard Answer"].endswith(literal)


@pytest.mark.parametrize(
    "link",
    [
        "[source](https://example.com/reference#part)",
        "<https://example.com/reference>",
        "[quick](#quick-answer)",
        "[detail](#a-detail)\n\n### A detail\nText.",
        "[detail](#a-detail-1)\n\n### A detail\nText.\n\n### A detail\nMore.",
        "[detail](#%D1%82%D0%B5%D0%BC%D0%B0)\n\n### Тема\nText.",
        "[another](question:js-fixture-002)",
        "[source][ref]\n\n[ref]: https://example.com/reference",
        "[ref][]\n\n[ref]: https://example.com/reference",
        "[ref]\n\n[ref]: https://example.com/reference",
    ],
)
def test_supported_links_and_fragments(link: str) -> None:
    parsed = parse_question(HEADER + BODY + link)
    assert parsed.question_references == (
        ("js-fixture-002",) if "question:js-fixture-002" in link else ()
    )


@pytest.mark.parametrize(
    "link",
    [
        "[x](javascript:alert(1))",
        "[x](jav&#x61;script:alert(1))",
        "[x](data:text/html,unsafe)",
        "[x](file:///etc/passwd)",
        "[x](../other.md)",
        "[x](/absolute/path)",
        "[x](//example.com/path)",
        "[x](https://user:secret@example.com/)",
        "[x](https:example.com)",
        "[x](https:///example.com)",
        "[x](https://)",
        "[x](#missing)",
        "[x](#)",
        "[x](question:../file)",
        "[x](question:js-fixture-001#quick-answer)",
        "[x](question:%2E%2E)",
        "[x][missing]",
        "[**formatted label**][missing]",
        "[multiline\nlabel][missing]",
        "[missing][]",
        "[x](https://example.com",
        "[x][ref]\n\n[ref]: javascript:alert(1)",
        "[unused]: file:///etc/passwd",
        "[ref]: https://example.com/a\n[ref]: https://example.com/b",
    ],
)
def test_unsafe_or_broken_links_fail(link: str) -> None:
    with pytest.raises(ContentValidationError):
        parse_question(HEADER + BODY + "\n" + link + "\n")


@pytest.mark.parametrize(
    "yaml_text",
    [
        "id: one\nid: two",
        "nested:\n  key: one\n  key: two",
        "key: &name value",
        "key: *name",
        "key: !!str value",
        "key: !custom value",
        "key: !!python/object/apply:os.system [echo forbidden]",
        "<<: {key: value}",
        "key: one\n---\nkey: two",
        "key: [unclosed",
        "? [a, b]\n: value",
        "42: value",
        "date: 2026-02-31",
    ],
)
def test_nonordinary_or_malformed_yaml_is_rejected(yaml_text: str) -> None:
    with pytest.raises(ContentValidationError):
        load_yaml(yaml_text, "fixture")


@pytest.mark.parametrize("text", [BODY, "\n" + HEADER + BODY, "---\nid: one\n", "--- \n"])
def test_frontmatter_must_be_first_and_delimited(text: str) -> None:
    with pytest.raises(ContentValidationError):
        parse_question(text)


def test_crlf_and_missing_final_newline() -> None:
    text = (HEADER + BODY).rstrip("\n")
    assert parse_question(text).card == parse_question(text.replace("\n", "\r\n")).card


def test_escaped_brackets_are_literal_text() -> None:
    parse_question(HEADER + BODY + r"\[x][missing] is a literal example, as is plain [text].")


def test_invalid_metadata_and_missing_answers_use_safe_diagnostics() -> None:
    for text in (
        HEADER.replace("priority: core", "priority: private-invalid-value") + BODY,
        HEADER + "## Quick Answer\nOnly one answer.\n",
        HEADER + "## Quick Answer\n\n## Standard Answer\nText\n",
        HEADER.replace("estimated_minutes: 3\n", "") + BODY,
    ):
        with pytest.raises(ContentValidationError) as caught:
            parse_question(text)
        assert "private-invalid-value" not in str(caught.value)


@pytest.mark.parametrize("status", ["draft", "review", "archived"])
def test_unpublished_card_may_have_empty_body_but_is_still_validated(status: str) -> None:
    header = HEADER.replace("status: published", f"status: {status}")
    assert parse_question(header).card.sections == {}
    with pytest.raises(ContentValidationError):
        parse_question(header + "## Quick Answer\n ")
