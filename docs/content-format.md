# Content format v1 (B-02 schema, B-03 enforcement, B-05 corpus)

Git-managed UTF-8 Markdown/YAML is the only canonical content store. This document
defines the file contract, not HTTP DTOs. Pydantic schemas live in
`app/infrastructure/content/schemas.py`; they accept decoded data without I/O.
Domain/application code must not depend on these file-boundary schemas.

## Taxonomy: Track → Topic → Concept → Question

A track is a role view containing weighted references to canonical topics. A topic
can appear in several tracks. Each concept belongs to one topic; each question
belongs to one concept and repeats its topic ID for convenient validation/filtering.
Question membership is derived from frontmatter, not maintained again in concepts.
Different role profiles share the same question ID, file, and learning history.

Every taxonomy entry requires `id`, `slug`, `title`; `description` is optional.
IDs/slugs use lowercase ASCII kebab-case, begin with a letter, and contain at most
128 characters: `[a-z][a-z0-9]*(?:-[a-z0-9]+)*`. No paths, spaces, underscores,
empty segments, or case normalization. IDs and slugs are unique within each
taxonomy kind; question IDs and question slugs are globally unique across cards.
All titles/descriptions must contain non-whitespace text.

Each YAML file is a single mapping with exactly one required root key:

| File / schema | Root | Entry-specific fields |
| --- | --- | --- |
| `taxonomy/tracks.yaml` / `TracksFile` | `tracks: [...]` | Required `topics: [{topic_id, weight}]`; unique topic IDs per track |
| `taxonomy/topics.yaml` / `TopicsFile` | `topics: [...]` | Common taxonomy fields only |
| `taxonomy/concepts.yaml` / `ConceptsFile` | `concepts: [...]` | Required `topic_id`; optional `prerequisites: [concept_id, ...]` |
| `aliases.yaml` / `AliasesFile` | `aliases: [...]` | Entries `{from_id, to_id}`; unique `from_id`, no self-target |

Track weights are positive YAML integers, relative within that track. They express
editorial importance, not mastery or a scheduling algorithm. Empty lists are valid.
Concept prerequisites reference concepts; question prerequisites reference questions.
They may cross topics, cannot repeat, cannot reference themselves, and must form
acyclic graphs. All references must resolve; a question's `topic_id` must equal
the topic of its concept. B-03 enforces these cross-file and graph checks.

For example, the two role profiles in `content/taxonomy/tracks.yaml` both reference
`javascript-promises`; there is only one copy of each Promise card.

## Question frontmatter

Each `.md` starts with a line containing exactly `---`, followed by one YAML
mapping and a closing `---` line. File location is organizational, never identity.
Unknown fields are errors, including answer text placed in YAML. Duplicate YAML
mapping keys are rejected by the loader before Pydantic sees a mapping.
Use ordinary scalar/list/mapping YAML; custom tags, anchors, aliases, merge keys,
and multiple YAML documents are outside this format.

All ten core fields are required in **every status**, so even incomplete draft
bodies have stable identity and taxonomy. This is stricter than the published
minimum and avoids several incompatible frontmatter shapes.

| Field | Type / values |
| --- | --- |
| `id` | Immutable content ID; recommended prefix such as `js-promises-001` |
| `slug` | Human-readable content ID syntax; mutable with collision review |
| `title` | Nonblank question text |
| `topic_id`, `concept_id` | Canonical taxonomy IDs |
| `difficulty` | `junior`, `middle`, `senior` |
| `priority` | `core`, `important`, `optional` |
| `estimated_minutes` | Positive integer, no numeric strings, floats, or booleans |
| `status` | `draft`, `review`, `published`, `archived` |
| `content_revision` | Positive integer, starting at 1; same strictness as minutes |

Optional metadata:

| Field | Type / default |
| --- | --- |
| `tags` | Unique list of kebab-case labels; `[]` |
| `prerequisites` | Unique list of question IDs; `[]` |
| `source_references` | List of `{title, url}`; `[]` |
| `technology_version` | Nonblank runtime/version caveat; absent or `null` when unknown |
| `last_verified_at` | Calendar date `YYYY-MM-DD`, quoted or unquoted; absent/`null` when unverified |
| `previously_difficult` | YAML boolean; `false`; historical editorial context, not a review result |

Sources require a nonblank title and absolute HTTP(S) URL with a host, no
credentials or whitespace. Fragments are allowed. No `javascript:`, `data:`,
`file:`, or relative source URLs. The schema checks syntax, never fetches URLs.
`source_references` is the single canonical source field; the PRD's earlier
`documentation_links` suggestion is not a second supported field.

`last_verified_at` records a factual source check, not publication approval or
an API timestamp. It rejects datetimes and numeric epochs. Record only checks
actually performed; do not infer chat provenance or past difficulties.

## Markdown body

Only these case-sensitive top-level **ATX H2** section names are supported:

| Heading | Requirement |
| --- | --- |
| `## Quick Answer` | Required and nonblank for `published`; usually 2–5 sentences |
| `## Standard Answer` | Required and nonblank for `published`; concise mechanics and an example/pitfall |
| `## Deep Dive` | Optional |
| `## Code Examples` | Optional; fenced display-only examples |
| `## Senior Notes` | Optional |
| `## Pitfalls` | Optional |

Use that order when authoring; semantic validation does not require ordering.
Every present section must have non-whitespace content, even on unpublished cards.
Unknown or repeated H2 sections are errors. Do not use H1, Setext headings, closing
ATX hashes, or prose before the first section. Canonical H2 markers start at column
zero. H3–H6 are allowed inside an H2 section and stay in that section's Markdown;
they do not become new fields. Nested headings cannot precede the first H2.

The B-03 parser tracks backtick and tilde fences (at least three matching
characters, up to three leading spaces). A closing fence uses the same character,
at least the opening length, and no trailing info string. Reject unclosed fences.
Heading-like lines inside fences are literal code, including `## Quick Answer`.
Preserve fenced code, indentation, internal newlines, inline code, lists, and
nested headings. Never execute examples or attach run/live/playground directives.
Fences must be top-level, not inside a list or blockquote; use up to three leading
spaces. Their optional info string is a single language label containing ASCII
letters, digits, `_`, `+` or `-`. Additional attributes/directives and indented
code blocks are rejected; `run`, `live` and `playground` labels are reserved and
rejected too. Use fenced or inline code for examples.

Raw block/inline HTML, HTML comments, MDX/JSX components, MDX import/export and
expression interpolation, scripts, iframes, and embeds are prohibited. Literal
HTML/JSX examples are permitted only as inert inline/fenced code. This is a
Markdown syntax policy; a Pydantic string check is **not** an HTML sanitizer.
Literal braces in prose also belong in inline/fenced code; the parser reserves
braces outside code to reject MDX expressions. It never renders Markdown to HTML.

Markdown links allow HTTP(S), same-card heading fragments, and `question:<id>`
cross-references; the latter avoid file paths as identity. Fragment targets and
question references must resolve. No relative filesystem links,
protocol-relative URLs, unsafe schemes, or images/embedded resources in v1.
External-link availability is checked separately, never in normal builds or HTTP
requests. A future renderer must enforce the same inert Markdown policy.

Inline links, HTTP(S) autolinks and reference-style links are supported. Explicit
full/collapsed references with missing definitions, duplicate definitions and
malformed inline destinations fail validation. A standalone `[word]` without a
definition is ordinary text. Unused definitions are validated too. Definitions
are scoped to the full card, so a future renderer must retain that context when
presenting individual answer sections.

Same-card heading anchors include H2 and nested H3–H6 headings. Take the plain
heading text (including inline-code text), lowercase it, remove characters other
than Unicode word characters, whitespace and hyphens, then replace each whitespace
character with `-`. Repeated anchors receive `-1`, `-2`, etc. until unique, in
document order. Fragment URLs are percent-decoded before lookup. Cross-card links
are exactly `question:<id>` without fragments or queries.

Published prerequisites and question links must resolve to published cards,
possibly through a valid direct alias; unpublished cards may reference any
existing card. Both original and alias-resolved prerequisite graphs must be
acyclic. Two prerequisites resolving to the same canonical ID are rejected.
Public domain objects expose canonical prerequisite IDs; original Markdown link
text and historical archived files stay unchanged.

`QuestionCard` receives `{frontmatter: {...}, sections: {"Quick Answer": "...", ...}}`
after parsing. It validates known section names, nonblank bodies, and the two
published answers. It preserves section strings; it neither parses Markdown nor
detects duplicate headings already lost by a caller constructing a dictionary.

## Lifecycle, identity, and historical progress

`draft → review → published → archived` is the editorial lifecycle. A draft can
omit answers; review means ready for a human to check. Only published cards will
enter the normal catalog. Archived cards retain their identity and history.
Schema validity alone does not authorize publication; human editorial approval
and source verification are required. Corrections to published material require
another editorial review; a failed check must not silently republish a card.

Move/rename files without changing `id` or incrementing `content_revision` just
for the path change. Increment the revision for substantive answer corrections,
changes to examples that change the lesson, or changes of scope within the same
question. Typo/format/source-check-date/status-only changes need no increment.
A major conceptual replacement gets a **new ID**, never recycled meaning.

Archive instead of deleting a question with history. For a true duplicate merge,
keep the old file archived and add a direct alias to the surviving published ID:

```yaml
aliases:
  - from_id: js-promises-099
    to_id: js-promises-001
```

This is illustrative, not a real retired card. Several old IDs may point to one
survivor, but alias chains/cycles are forbidden. An alias source must be an archived
card; its target must be a canonical published card, not another alias. An archived
card without a replacement has no alias and stays unavailable for new reviews.
Do not alias materially different concepts merely to reuse learning progress.

Repository lookup resolves old IDs through the alias. Existing review events keep
their original `question_id` and `content_revision`; aliases must not rewrite
immutable events. Do not silently combine/delete FSRS states for merged cards:
any state migration needs a separate documented policy. This stage creates no
progress tables or migration. See [ADR-BE-005](adr/005-content-identity.md).

## Pilot cards and review record

The original three AI-authored examples were checked against the linked documentation on
2026-12-21 and deliberately remain **`review`**, pending human editorial approval:

| Card | Facts checked / sources |
| --- | --- |
| [Promise before timeout](../content/questions/javascript/event-loop/js-event-loop-001.md) | Microtasks versus tasks: [MDN microtasks](https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide); timer scheduling: [WHATWG timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) |
| [Synchronous executor](../content/questions/javascript/promises/js-promises-001.md) | Executor and resolution: [MDN Promise constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise); deferred reactions: [MDN then](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then) |
| [Await a fulfilled Promise](../content/questions/javascript/promises/js-promises-002.md) | Synchronous prefix: [MDN async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function); deferred continuation: [MDN await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await) |

Examples were reasoned through and source-checked, not executed by the backend or
the tests. No private conversations were imported. Before publication, a human
must review the explanations, expected code output, runtime caveats and sources,
then record approval in the content change. `last_verified_at` does not claim that
this human review already occurred. Thus B-02's editorial subtask remains open.

B-05 expands the set to **33 review cards** (10 Event Loop, 23 Promises) with
30 new immutable IDs and six additional concepts under the existing two topics.
The original three cards retain their IDs, bodies, revisions and recorded
verification dates. Their sources were rechecked alongside the new cards on
2026-12-26; that batch check is recorded in the
[B-05 review inventory](b05-content-review.md). Every new card records that date
in `last_verified_at`. There are no format/schema changes, aliases or retirements.
The inventory describes distinct learning objectives, source checks, static
10–20-minute selections and the pending human publication gate.

## Enforcement and build behavior

B-02 tests decoded YAML schemas, required fields, values, unknown keys, taxonomy
ID/slug duplicates, repeated memberships/prerequisites, aliases' local shape,
and already separated answer sections. Tests also inspect the three fixed sample
files using their known simple layout.

B-03 adds the production parser, duplicate YAML-key/H2 detection, HTML/MDX/link
enforcement, cross-file references and cycles, global question collisions,
published-only index, domain port/file adapter, and lint/index scripts. PyYAML
6.0.3 is now a runtime dependency; Markdown tokens come from
[markdown-it-py 4.0.0](https://markdown-it-py.readthedocs.io/en/latest/using.html).
YAML decoding uses restricted
[SafeLoader](https://pyyaml.org/wiki/PyYAMLDocumentation) construction.

Required inputs are `taxonomy/{tracks,topics,concepts}.yaml`, `aliases.yaml`, and
the `questions/` directory. Empty valid lists/directories are allowed. All `.md`
files under `questions/` are scanned in sorted path order; symlinks in that tree,
the required directories and YAML inputs are rejected. Files must be UTF-8;
CRLF is normalized to LF. Every file must pass before a snapshot becomes available.
Validation reports the first failure; fix it and rerun the linter to continue.

`lint_content.py` validates all statuses. `build_content_index.py` builds the same
full snapshot and prints a deterministic diagnostic manifest of IDs/groups/counts.
Neither fetches links, executes snippets or writes canonical content. The server
builds once in its startup lifespan and serves future repository reads entirely
from immutable memory; content changes require a restart. Missing/invalid content
prevents startup. Review/archived/draft cards never enter public question groups.
The 33 unapproved B-05 cards therefore produce a valid empty public catalog.
Corpus tests now use the production parser, check complete answers, sources,
runtime metadata and exact text duplicates. A separate integration test simulates
publication of the entire set only in a temporary copy, checking published
references and paginated HTTP reads. Focused parser/API scenarios retain the
three-card fixture. No test executes JavaScript or fetches source links.

This stage introduces no database or HTTP/OpenAPI change. B-04 owns the catalog
API and frontend contract; no frontend update is required for B-03.
