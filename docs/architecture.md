# Interview Hub — Backend Architecture Specification

> **Repository:** `interview-hub-backend` (independent Git repository)  
> **Document version:** 1.0 · 2026-12-11  
> **Stack:** Python · FastAPI · Pydantic · SQLAlchemy · PostgreSQL · Py-FSRS  
> **Related documents:** [PRD](prd.md) · `Frontend Architecture Specification` (separate repository)

## 1. Purpose and boundaries

Backend is the system of record for **learning content** and **learning state**, stored in different ways:

- **Git:** Markdown with YAML frontmatter for questions/answers; JSON/YAML for quizzes, taxonomy and reference metadata.
- **PostgreSQL:** study profile, grades, attempts, FSRS state, session history, preferences, and data required for statistics.

Backend publishes a typed REST API. Next.js never reads Backend files or PostgreSQL directly.

### Architectural style

**Modular monolith + pragmatic Hexagonal Architecture (Ports & Adapters).** Domain policies for reviews, scheduling, content identity, and assessment must be independent of FastAPI, ORM, filesystem, and any particular AI provider.

Do not create interfaces for trivial functions. Introduce ports where infrastructure is actually replaceable: `ContentRepository`, `ProgressRepository`, `ReviewScheduler`, and, later, `Importer` / `LLMProvider`.

## 2. Stack and infrastructure

| Area | Choice | Rule |
|---|---|---|
| HTTP API | FastAPI | OpenAPI contract, versioned `/api/v1` |
| Schemas | Pydantic v2 | Explicit DTOs and aliases for camelCase JSON |
| Persistence | SQLAlchemy 2 + Alembic | Async sessions; migrations committed to Git |
| Database | PostgreSQL | Dynamic data only; JSONB allowed for serialized FSRS state |
| Scheduling | Py-FSRS | Adapter with pinned library version |
| Content parser | YAML frontmatter + Markdown-aware section parser | Explicit schemas and publish-time lint |
| Content validation | Pydantic | Validate questions, quizzes, and taxonomy at build/startup |
| Dependency management | `uv` / `pyproject.toml` | Reproducible lockfile |
| Static checks | Ruff, mypy | CI quality gates |
| Tests | pytest, httpx, testcontainers or dedicated test PostgreSQL | Unit/integration/contract |
| DB migrations | Alembic | State tables only, never Markdown content |
| Background jobs | **Not required in MVP** | P1 import can begin as CLI |

**Do not add in MVP:** Redis, Celery, message brokers, vector DB, GraphQL, Kubernetes, RAG.

## 3. Repository structure

```text
interview-hub-backend/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── v1/
│   │   │   ├── tracks.py
│   │   │   ├── topics.py
│   │   │   ├── questions.py
│   │   │   ├── reviews.py
│   │   │   └── statistics.py
│   │   ├── schemas/
│   │   └── dependencies.py
│   ├── domain/
│   │   ├── content/
│   │   │   ├── entities.py
│   │   │   └── ports.py
│   │   ├── study/
│   │   │   ├── entities.py
│   │   │   ├── policy.py
│   │   │   └── ports.py
│   │   └── assessment/                # P1
│   ├── application/
│   │   ├── content/
│   │   │   ├── list_questions.py
│   │   │   └── get_question.py
│   │   ├── study/
│   │   │   ├── grade_review.py
│   │   │   └── list_due_reviews.py
│   │   ├── statistics/
│   │   │   └── get_overview.py
│   │   └── import_chat/               # P1
│   ├── infrastructure/
│   │   ├── content/
│   │   │   ├── file_repository.py
│   │   │   ├── frontmatter_parser.py
│   │   │   ├── markdown_sections.py
│   │   │   └── content_index.py
│   │   ├── db/
│   │   │   ├── models.py
│   │   │   ├── repositories.py
│   │   │   └── session.py
│   │   ├── scheduler/
│   │   │   └── fsrs_adapter.py
│   │   └── ai/                        # P2
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   └── errors.py
│   └── composition.py
├── content/
│   ├── taxonomy/
│   │   ├── tracks.yaml
│   │   ├── topics.yaml
│   │   └── concepts.yaml
│   ├── questions/
│   │   ├── javascript/
│   │   │   ├── event-loop/
│   │   │   │   └── js-event-loop-001.md
│   │   │   └── promises/
│   │   ├── typescript/
│   │   ├── react/
│   │   ├── nodejs/
│   │   └── ...
│   ├── quizzes/                      # P1
│   │   └── javascript/
│   └── aliases.yaml                   # old IDs -> canonical IDs
├── scripts/
│   ├── lint_content.py
│   ├── build_content_index.py
│   ├── export_openapi.py
│   └── import_chats.py                # P1
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── fixtures/
├── alembic/
├── docs/
│   ├── prd.md
│   ├── architecture.md
│   ├── implementation-plan.md
│   ├── content-format.md
│   ├── openapi-policy.md
│   └── onboarding.md
├── .github/workflows/ci.yml
├── AGENTS.md
├── .env.example
├── Dockerfile
├── compose.yaml                      # BE and local DB, no FE dependency
├── pyproject.toml
└── uv.lock
```

This structure is an architectural target, not an instruction to create all placeholder modules during bootstrap.

### Dependency direction

```text
api ------------------┐
                      v
                 application ------> domain
                      ^                 ^
                      |                 |
                 infrastructure --------┘
```

More precisely: `domain` imports neither `application` nor `api`, `infrastructure`, ORM, or FastAPI. `application` uses domain ports. `infrastructure` implements those ports. The composition root wires concrete dependencies. HTTP handlers invoke application use cases through dependency injection.

## 4. Content model: Markdown as the source of truth

### Single-question file

Example: `content/questions/javascript/event-loop/js-event-loop-001.md`:

~~~markdown
---
id: js-event-loop-001
slug: promise-before-timeout
title: "Why does Promise.then run before setTimeout(fn, 0)?"
topic_id: javascript-event-loop
concept_id: js-task-queues
difficulty: middle
priority: core
estimated_minutes: 3
status: published
content_revision: 1
tags: [async, promises, event-loop]
prerequisites: [js-call-stack-001]
technology_version: "JavaScript / browser event loop"
last_verified_at: 2026-12-11
source_references:
  - title: "MDN: Using microtasks in JavaScript"
    url: "https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide"
---

## Quick Answer

In a typical browser, a Promise reaction runs as a microtask,
while a setTimeout callback is scheduled as a separate task.
After synchronous execution ends, queued microtasks are drained
before the browser moves on to another task.

## Standard Answer

A Promise reaction is queued as a microtask. A timer schedules a task;
even a zero-millisecond delay does not imply immediate execution.

## Code Examples

```javascript
console.log('A');
setTimeout(() => console.log('B'), 0);
Promise.resolve().then(() => console.log('C'));
console.log('D');
// A D C B
```

## Senior Notes

A long chain of microtasks can delay subsequent tasks and rendering.
Always clarify the runtime: Node.js and browsers differ in scheduling details.

## Pitfalls

- `setTimeout(fn, 0)` does not guarantee execution after 0 ms.
~~~

### Content rules

The concrete B-02 file contract is defined in [content-format.md](content-format.md).
Its Pydantic schemas live in `app/infrastructure/content/schemas.py`, isolated
from domain entities and HTTP DTOs. B-02 adds source-checked `review` examples;
B-03 implements filesystem parsing, reference resolution and indexing. Human
editorial approval of the examples remains pending.

- Frontmatter holds concise metadata; longer explanations remain in Markdown sections.
- Recognized top-level sections: `Quick Answer`, `Standard Answer`, `Deep Dive`, `Code Examples`, `Senior Notes`, and `Pitfalls`. The parser must define how nested/unknown headings are handled. Missing required sections fail validation.
- `Quick Answer` and `Standard Answer` are mandatory for `published`; `Deep Dive` is optional.
- `id` and `content_revision` are independent of pathname; increase `content_revision` whenever the meaning or correctness of an answer changes.
- `source_references` must point to documentation or genuinely used source materials; prioritize official references.
- Raw inline HTML, MDX, `<script>`, embedded frames, and similar executable constructs are unsupported.

### Statuses and quality gates

`draft` → `review` → `published` → `archived`.

- Catalog API returns `published` questions by default.
- Validation rejects duplicate IDs, unknown topics, broken prerequisites, dependency cycles, invalid priority/level, malformed links and forbidden schemes.
- Availability checks for external sites are a **separate periodic task**, not a network-dependent build blocker.
- Moving a Markdown file must not change question identity.
- Archive/merge uses aliases and explicit review-history retention/migration; never silently discard a card's identity.

### Tracks, topics, and concepts

- `tracks.yaml`: Senior Frontend / Full-Stack / Backend role profiles with topic membership and weights.
- `topics.yaml`: canonical topics, potentially shared across multiple tracks.
- `concepts.yaml`: concepts, prerequisite relationships, and question membership.
- Publish by `topic_id`; do not duplicate files for each role.

### Indexing

At build or startup: **scan → parse YAML → parse Markdown sections → validate with Pydantic → resolve references → build read-only in-memory index**. During MVP, keep the index in memory. Restart the app or explicitly reload in development when files change. Do not reparse every Markdown file during every HTTP request.

B-03 implements this pipeline in `app/infrastructure/content`. `loader.py` reads
the operator-selected `CONTENT_DIR`, rejecting symlinks/missing inputs;
`frontmatter_parser.py` rejects duplicate YAML keys, custom tags and anchors.
`markdown_sections.py` uses pinned CommonMark tokens to locate headings, validate
inert syntax and preserve original section slices. `references.py` validates
the complete catalog, including unpublished files, before `content_index.py`
converts published cards to frozen domain values. Maps are read-only and nested
collections are immutable tuples. All question groups are sorted by stable ID.

The FastAPI lifespan in `composition.py` creates one `FileContentRepository`
per startup and places it in application state for future use-case wiring. An
invalid catalog prevents startup; OpenAPI generation alone does not scan files.
Reads are ID/alias lookups and cached topic/track filters, with no filesystem or
network I/O. No live reload or catalog HTTP routes are added in B-03.

Both offline CLI scripts use this same pipeline. The index-build command prints
a deterministic diagnostic manifest, not another canonical store. Precise
syntax and reference policies are documented in [content-format.md](content-format.md).

If the corpus grows, use a generated, versionable JSON index as a build artifact, not as a second independently edited truth. SQLite FTS or a search engine is optional after observing a real need. Do not copy full card bodies into PostgreSQL merely for search.

## 5. Structured quiz questions (P1)

Quiz JSON references a stable `questionId`, but correct answers do **not** belong in ordinary public Question API responses.

```json
{
  "id": "quiz-js-event-loop-001",
  "questionId": "js-event-loop-001",
  "kind": "single_choice",
  "prompt": "What is the output order for this example?",
  "options": [
    {"id": "a", "label": "A B C D"},
    {"id": "b", "label": "A D C B"},
    {"id": "c", "label": "A D B C"}
  ],
  "answerKey": "b",
  "explanation": "Promise microtasks run before the next timer task."
}
```

A quiz session returns only the prompt/options, **not `answerKey`**. Reveal correctness/explanation after submission or session completion according to assessment policy. Do not expose answer keys through another unprotected endpoint.

User-supplied JS/Python code is not executed in MVP. A future P2 code runner requires isolated sandboxing, resource limits, network restrictions, and side-effect protection.

## 6. Domain model and invariants

### Core entities

- `Question`: published card with immutable identity and current `content_revision`.
- `Topic`, `Concept`, `Track`: catalog entities and role-weight relationships.
- `StudyProfile`: one local profile, migratable to future authentication.
- `ReviewState`: one current FSRS card per `(profile_id, question_id)`.
- `ReviewEvent`: immutable grading fact with an idempotency key.
- `StudySession`: grouping of questions with start/end timestamps.
- `QuizAttempt` (P1): objective assessment event, distinct from `ReviewEvent`.

### Invariants

1. Reject grading unknown/archived content unless explicit alias handling allows it.
2. Every `gradeReview` is idempotent on `(profile_id, request_id)`.
3. FSRS state and its review event are written atomically.
4. Concurrent grades must not cause lost updates.
5. Statistics are derived from persisted events, never invented to fill the UI.
6. Revising an answer does not erase history; a fundamental change to a question's identity requires a new `question_id`.

## 7. PostgreSQL — persistent learning data

**B-06 implementation:** [ADR-BE-003](adr/003-progress-persistence.md) records the
five-table schema, seed identity, versioned snapshots, UTC behavior, async ports
and isolated migration tests. `profile_settings` remains optional/deferred.
`app/domain/study` defines persistence values/ports; `app/infrastructure/db`
implements them with transaction-scoped repositories. Composition owns a lazy
engine and disposes it on shutdown; the existing catalog remains DB-independent.
Alembic alone creates schema and seeds the local profile.

The table below remains the target MVP model. Per B-06's explicit restriction,
foreign keys currently point only to `study_profiles`: session-item UUIDs are
logical references, with ownership checks reserved for a future session write
use case. There are no session workflows or endpoints in B-06.

### MVP tables

| Table | Key columns | Purpose |
|---|---|---|
| `study_profiles` | `id uuid PK`, `display_name`, `created_at`, `timezone` | Single local profile, future auth migration |
| `review_states` | `profile_id`, `question_id`, `fsrs_card jsonb`, `due_at`, `last_reviewed_at`, `scheduler_version`, `serialization_version`, `scheduler_parameters jsonb`, `updated_at`, `version` | Current FSRS state |
| `review_events` | `id uuid`, `profile_id`, `question_id`, `request_id`, `rating`, `reviewed_at`, `state_before jsonb`, `state_after jsonb`, `content_revision` | Immutable review history/audit |
| `study_sessions` | `id`, `profile_id`, `kind`, `started_at`, `finished_at` | Review session records |
| `study_session_items` | `session_id`, `question_id`, `position`, `review_event_id nullable` | Question/session relation |
| `profile_settings` | `profile_id`, `daily_minutes`, `desired_retention`, `selected_track` | Personal preferences |

### Constraints and indexes

- `review_states PRIMARY KEY (profile_id, question_id)`.
- `review_events UNIQUE (profile_id, request_id)`.
- `INDEX review_states(profile_id, due_at)`.
- `INDEX review_events(profile_id, reviewed_at DESC)`.
- Foreign keys to `study_profiles`, but **no FK `question_id` to an SQL questions table**; question definitions are in Git.
- `review_states.version` can support optimistic concurrency; alternatively use `SELECT ... FOR UPDATE`. Pick one coherent strategy and test concurrent submissions. For initial review-state creation, use a lockable profile row or safe insert/unique-conflict retry.

### Py-FSRS specifics

Use the Card serialization supported by the **pinned** Py-FSRS version and persist the scheduler version and required parameters. Do not invent a custom scheduling formula. When upgrading the library, run fixed-history migration/regression fixtures and account for serialization changes.

Keep **recall difficulty** (FSRS rating) separate from **objective answer correctness** (quiz grading). Any integration between them must be an explicit domain policy, never two implicit grading events.

## 8. API v1 — routes and semantics

**Base path:** `/api/v1`  
**Wire format:** camelCase JSON; UUIDs and timezone-aware ISO 8601 timestamps are serialized as strings.  
**Error shape:** `{ "error": { "code": "...", "message": "...", "details": ... }, "requestId": "..." }`.

### MVP endpoints

| Method | Path | Behavior |
|---|---|---|
| `GET` | `/healthz` | Liveness, outside `/api/v1` |
| `GET` | `/api/v1/tracks` | Role profiles and tracks |
| `GET` | `/api/v1/topics` | Topics with `track`, `priority` filters |
| `GET` | `/api/v1/topics/{slug}` | Topic and concepts |
| `GET` | `/api/v1/questions` | Paginated questions filtered by topic/difficulty/priority |
| `GET` | `/api/v1/questions/{id}` | Full question with Markdown answer sections |
| `GET` | `/api/v1/reviews/due` | Due review queue |
| `POST` | `/api/v1/reviews/grade` | Persist a rating and calculate FSRS transition |
| `GET` | `/api/v1/statistics/overview` | Real progress metrics and coverage |

The five catalog GET routes are implemented in **B-04**; **B-07** adds
`POST /api/v1/reviews/grade`; **B-08** adds the due queue and statistics reads.
The consumer contract is frozen as
[OpenAPI v0.4.0](openapi/v0.4.0.json), with exact fields and examples in
[openapi-policy.md](openapi-policy.md).

`CatalogQueries` in `app/application/content/catalog.py` orchestrates reads over
`ContentRepository`. Composition creates it with the startup file snapshot;
`app/api/dependencies.py` exposes the wired instance to thin routes. Application
results are immutable domain values/pages, without Pydantic or filesystem imports.
Transport maps these to explicit camelCase DTOs and maps `CatalogNotFound` to
the established 404 envelope. No request rescans content or writes state.

All three lists return `{items, total, offset, limit}` with `offset >= 0`,
`1 <= limit <= 100` (default 20), and ascending immutable-ID order. Filters
intersect before pagination; `total` is the filtered count. Questions accept
`topic` ID, `difficulty` and `priority`; topics accept `track` ID and `priority`.
Because taxonomy has no priority field, topic priority means presence of a
published question of that priority, not track weight. Unfiltered taxonomy
remains visible even with zero published questions. Unknown valid filters return
empty pages; unknown detail IDs/slugs return 404. Unknown query keys and invalid
parameters return the documented 422 envelope.

Question lists return summaries; detail returns all supported answer sections
and source metadata. Absent optional sections are explicit nulls. Direct aliases
return the canonical published card with HTTP 200. Topic detail includes only
that topic's concepts sorted by ID. Editorial `lastVerifiedAt` stays a date,
not a fabricated timestamp. Catalog reads do not write progress or publish content.

### P1 endpoints

| Method | Path | Behavior |
|---|---|---|
| `POST` | `/api/v1/quiz-sessions` | Create a quiz session |
| `GET` | `/api/v1/quiz-sessions/{id}` | Current question without answerKey |
| `POST` | `/api/v1/quiz-sessions/{id}/responses` | Submit a quiz answer |
| `POST` | `/api/v1/quiz-sessions/{id}/finish` | Finish and score a session |
| `POST` | `/api/v1/sprints` | Generate a personal preparation plan |
| `GET` | `/api/v1/sprints/{id}` | Retrieve plan and progress |
| `POST` | `/api/v1/imports` | Draft import (local/protected only) |
| `GET` | `/api/v1/imports/{id}` | Import status and drafts |

### Example Question DTO

```json
{
  "id": "js-event-loop-001",
  "slug": "promise-before-timeout",
  "title": "Why does Promise.then run before setTimeout(fn, 0)?",
  "topicId": "javascript-event-loop",
  "conceptId": "js-task-queues",
  "difficulty": "middle",
  "priority": "core",
  "estimatedMinutes": 3,
  "contentRevision": 1,
  "answer": {
    "quick": "... Markdown ...",
    "standard": "... Markdown ...",
    "deepDive": "... Markdown ..."
  },
  "sourceLinks": [
    {"title": "MDN: Using microtasks", "url": "https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide"}
  ]
}
```

### Review grade request/response

```json
{
  "questionId": "js-event-loop-001",
  "rating": "good",
  "requestId": "ad3f24b8-3e89-490e-9ee6-78c4d6281a0f"
}
```

Response to `POST /api/v1/reviews/grade`:

```json
{
  "questionId": "js-event-loop-001",
  "rating": "good",
  "reviewedAt": "2026-12-11T18:00:00Z",
  "nextDueAt": "2026-12-16T18:00:00Z",
  "reviewEventId": "fe292181-f70b-412b-9714-4e4c98c08733"
}
```

Dates are **illustrative**, not predetermined FSRS intervals.

### Error semantics

- `400`: malformed parameters where appropriate.
- `404`: unknown ID.
- `409`: conflicting state, version, or re-used idempotency UUID with different payload.
- `422`: Pydantic validation error, normalized to the agreed response shape.
- `429`: potential rate limits on future AI/import endpoints.
- `500`: server error with `requestId`; no sensitive internal details exposed.

For catalog lists, B-04 fixes **offset + limit** with bounded `limit` and stable
ordering before FE integration. The exact parameters and schemas are versioned
in OpenAPI v0.2.0.

## 9. GradeReview use case

**Implemented in B-07:** `app/application/study/grade_review.py` orchestrates
domain ports; `app/infrastructure/scheduler/fsrs_adapter.py` wraps pinned
**fsrs 6.3.4** with full native Card/settings serialization and fixed regression
fixtures. [ADR-BE-004](adr/004-fsrs-transactional-grading.md) records the fixed
policy (upstream defaults, fuzzing disabled), codec validation, backwards-clock
rejection, alias/retry identity and migration boundaries. B-06 storage requires
no schema change. Composition wires the use case once; HTTP maps camelCase DTOs
and errors only. The catalog and health still work without a running database.

### Algorithm

1. API validates `questionId`, UUID `requestId` and rating.
2. `ContentRepository` verifies published question status and resolves supported aliases.
3. Within a READ COMMITTED transaction, select/lock the seeded local profile row with `FOR UPDATE` before any progress read. A missing seed is 503. Look up `(profile_id, request_id)` and return the original recorded response for identical canonical question ID/rating; conflicting reuse returns 409.
4. Load current `ReviewState` under the selected consistency strategy; if absent, initialize a new FSRS Card.
5. Sample the UTC clock under the lock. `PyFsrsScheduler` derives the next Card and `dueAt` exactly once for a new UUID.
6. Persist new state and immutable review event (including before/after); commit atomically.
7. After successful commit, return `reviewedAt`, `nextDueAt`, and `reviewEventId`.

### Concurrency and failure behavior

- `UNIQUE(profile_id, request_id)` is the final defense against duplicate retries.
- Profile-row locking in local single-user MVP avoids races on both existing and **not-yet-created** card states. A future per-question strategy may be introduced through an ADR.
- Alternative row locking/version checks protect established card state, but missing state still requires safe insert/upsert or lock parent row.
- Test overlapping requests and transaction rollback between the state update and event insert.
- No HTTP success response may be emitted before the transaction commits.

Publication validation also applies to retries. Aliases resolve only new request
identity; they never rewrite historical events or automatically merge FSRS states.
The HTTP idempotency key is independent of the transport correlation header.

### Due queue and statistics reads (B-08)

`ListDueReviews` and `GetStatisticsOverview` combine `ContentRepository` with
read projections on `ProgressRepository`, using the existing unit of work.
Composition wires both once per lifespan. Each read loads the local profile
without a row lock, samples one aware clock normalized to UTC, and performs one
aggregate/page statement. Reads never invoke FSRS, create states, or write events.
Missing profile and database failures use the existing 503/500 envelope.

Due reads pass exact current published IDs to SQL, filter `due_at <= now`, and
sort `(due_at, question_id)` ascending before bounded offset/limit pagination.
A count joined to the bounded page retains `total` even on a past-end page.
One statement makes count/items consistent under READ COMMITTED while grades
continue normally. Only question ID and due time cross the persistence port;
the application attaches the cached content value and HTTP emits its summary.
No JSONB cards are decoded, no content is copied into SQL, and there is no N+1.

Overview uses SQL aggregates in one statement snapshot for all saved ratings,
distinct reviewed IDs intersecting current publication, and due count. Coverage
is the reviewed/published fraction, or null for an empty catalog. Counts include
all dates; no profile-timezone day buckets or quiz/mastery interpretation apply.
Separate HTTP requests see live data, not a shared cross-request snapshot.

Retired/missing/unpublished IDs remain in historical attempt/rating counts but
leave coverage and the actionable queue. Alias-source states/events do not
transfer to target IDs, applying ADR-BE-005 without merging history. Moves and
revisions preserve coverage; publication changes the denominator after restart.
The schema, migrations and scheduler policy are unchanged. See the API policy
for DTOs, zero-data behavior and the additive v0.4.0 frontend handoff.

## 10. Ports and repositories

Simplified application/domain contracts:

```python
from typing import Protocol

class ContentRepository(Protocol):
    def get_published_question(self, question_id: str) -> "Question | None": ...
    def list_questions(
        self, topic_id: str | None = None, *, track_id: str | None = None
    ) -> tuple["Question", ...]: ...

class ReviewScheduler(Protocol):
    def grade(self, current_state: "ReviewState | None", rating: str, now: "datetime") -> "ReviewState": ...
```

- `FileContentRepository` reads from the validated in-memory index.
- `SqlProgressRepository` implements persistence.
- `PyFsrsScheduler` encapsulates scheduling logic.
- Use cases depend on ports instead of directly opening files or SQL sessions.

## 11. Conversation import architecture (P1)

```text
ChatGPT export (local file; NEVER commit)
    ↓ parse conversations / roles / timestamps
explicit selection of technical conversations
    ↓ normalize → extract concepts/questions
candidate grouping + semantic deduplication (AI optional)
    ↓ generate draft Markdown/JSON with source references
schema validation + authoritative-docs verification
    ↓ human review: edit / approve / reject
publish approved content to Git
    ↓ content lint and index rebuild
```

### Privacy policy

- Default P1 mode: **local CLI processing**, never silently send the entire export to an LLM.
- Using an external LLM requires explicit permission for **selected technical excerpts** and removal/redaction of personal content.
- Keep drafts and `source_hash` in staging, but do not commit private raw conversations.
- AI produces drafts; it is not an authority. Validate sources and code separately.
- Retain reproducibility metadata: import batch ID, extractor version, source hashes, and duplicate-resolution reasons.

## 12. Interview Sprint algorithm (P1)

A deterministic planner does not require AI. Inputs: role, `days`, `minutesPerDay`, topic weights, due queue, history, estimated minutes, revision and coverage. Scores and scheduling choices must be explainable and testable.

Recommended process:

1. Gather Core/Important, due, weak and uncovered candidates.
2. Compute priorities from role-specific weights, card importance, age, missed attempts and recency.
3. Set topic quotas to avoid a single-subject monopoly.
4. Fill each day within its time budget, honoring mandatory due reviews.
5. Replan the remaining days based on recorded outcomes.

Do not equate 100% completion with 100% mastery. Version the planning algorithm so changes can be interpreted against historical metrics.

## 13. Security, configuration, and deployment

### Local MVP

```dotenv
# .env.example — placeholders, never real secrets
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
DATABASE_URL=postgresql+asyncpg://interview:local_password@127.0.0.1:5432/interview_hub
CONTENT_DIR=./content
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
DEFAULT_PROFILE_TIMEZONE=Europe/Kyiv
```

- The password above is an example only; do not commit actual `.env` values.
- Docker Compose must not expose PostgreSQL publicly; bind to `127.0.0.1` when host access is required.
- Without authentication, the API must never be publicly exposed. A future cloud release requires authentication, profile-level authorization, HTTPS, token/cookie policy, strict CORS and export/import protection.
- Future import endpoints need upload size/type limits and path traversal protection.
- Markdown and external links must not create SSRF: the API must not fetch arbitrary referenced URLs during normal request/render flows.
- Never log entire chat exports, personal answers or external LLM prompts.
- Backups: DB dump plus Git content history, with a restore test.

### Observability

- Correlation/request ID in HTTP responses.
- Structured logs of operation, latency and outcome, excluding private text.
- Health endpoint; readiness check if necessary; do not expose secrets in logs.
- P1 import metrics: successful, draft, rejected, duplicate counts.

## 14. Tests and contract discipline

### Content tests

- Frontmatter, mandatory answer sections, ID uniqueness.
- Topic/concept/alias/prerequisite references.
- Archive/merge retains question history and identity.
- Parser snapshots for code fences and unusual Markdown syntax.

### Domain tests

- Fixed Py-FSRS serialized-card fixtures and timezone-aware timestamps.
- Idempotent duplicate grading.
- Concurrent updates and rollback on injected failure.
- Due-time boundary and empty queues.
- Coverage/statistics from real data, including an empty database.

### HTTP and contract tests

- Pydantic response schemas agree with generated OpenAPI.
- Pagination, filters, status/error codes.
- Published versus draft/archived visibility.
- CORS and unknown `questionId` handling.
- Local performance smoke tests on 50, 500 and 2,000 cards, as nonbinding performance targets.

### CI pipeline

```text
uv sync --frozen
  → ruff check / ruff format --check
  → mypy
  → content lint + index build
  → pytest unit
  → pytest integration (PostgreSQL service)
  → OpenAPI schema snapshot diff
  → staged host-runtime compilation + loopback HTTP build smoke
```

B-09 implements this pipeline in `.github/workflows/ci.yml`. The supported API
runtime remains host Python; Docker supplies only PostgreSQL, as established in
B-01. `scripts/build_smoke.py` stages `app/` and `content/`, compiles the runtime,
starts `python -m app` with isolated configuration and checks health/catalog/live
OpenAPI over loopback. This replaces the proposed Docker-image gate without
adding an API image or changing deployment boundaries. PostgreSQL CI resources
are cleaned up even after a failed gate.

The [B-09 quality report](b09-quality-gates.md) maps security/architecture checks
to tests and records synthetic catalog timings and a disposable restore drill.
Benchmarks are reproducible local observations, not mandatory timing thresholds
or two-service E2E acceptance. Content publication and frontend integration remain
B-10 work.

### OpenAPI compatibility with FE

- Fix `operationId`, request/response DTOs, and error shape.
- Export a versioned OpenAPI artifact.
- Frontend pins **one specific** schema version and generates TS types; it never copies Python models manually.
- Breaking changes require a version bump or a managed compatibility window.

## 15. Initial implementation sequence

1. Bootstrap FastAPI, configuration, health, quality tools and local DB foundation.
2. Define Pydantic content models and `ContentRepository`; build parser/validator and a curated 3–5-card seed.
3. Publish `tracks/topics/questions` REST API and OpenAPI snapshot.
4. Add single profile, migrations, FSRS adapter, `gradeReview`, and due queue.
5. Implement statistics overview and coverage.
6. Add integration and contract tests and documented local execution.
7. Expand to 30–50 approved cards and complete MVP acceptance.
8. Only afterward: structured quizzes, conversation import and Sprint planning.

Use the Implementation Plan task IDs for exact ordering; some steps may run in parallel.

## 16. ADRs and AGENTS.md

Planned ADRs:

- **ADR-BE-001:** Content-as-code in Git instead of Content DB.
- **ADR-BE-002:** Modular monolith + pragmatic Hexagonal Architecture.
- **ADR-BE-003:** [PostgreSQL learning-state foundation](adr/003-progress-persistence.md) — accepted in B-06.
- **ADR-BE-004:** [FSRS adapter and transactional review events](adr/004-fsrs-transactional-grading.md) — accepted in B-07.
- **ADR-BE-005:** [Immutable question IDs, aliases, and revisions](adr/005-content-identity.md) — accepted in B-02.
- **ADR-BE-006:** OpenAPI-first cross-repository integration.

Root `AGENTS.md` documents commands, dependency direction, frontmatter rules, raw-export privacy, concurrent mutation testing, DB migrations, and mandatory documentation updates after API/content changes.

## 17. Official references

- FastAPI and OpenAPI: https://fastapi.tiangolo.com/features/
- Generated clients: https://fastapi.tiangolo.com/advanced/generate-clients/
- SQLAlchemy: https://docs.sqlalchemy.org/en/20/
- Alembic: https://alembic.sqlalchemy.org/en/latest/
- Pydantic: https://docs.pydantic.dev/latest/
- Py-FSRS: https://open-spaced-repetition.github.io/py-fsrs/

---

**Minimal first BE deliverable:** FastAPI and a working 3–5-question Markdown catalog, parser/linter, and `GET /api/v1/questions/{id}`. Expand to 30–50 verified questions and persisted review flows only after the content slice works.
