# AGENTS.md — Interview Hub Backend

> Repository: `interview-hub-backend` · Python + FastAPI  
> Role: operating instructions for AI coding agents working **only** in this repository.  
> Product: compact, accurate interview-preparation material and long-term learning progress.

## 0. Read first / precedence

1. Read this file, the user's task, the existing repository and `git status` before touching code.
2. When available, read `docs/prd.md`, `docs/architecture.md`, `docs/implementation-plan.md`, `docs/content-format.md`, `docs/openapi-policy.md`, and `docs/onboarding.md`. Do not assume documents or scripts exist before inspecting them.
3. If requirements conflict with established behavior or architecture, surface the conflict and make the smallest safe change; no silent architectural redesign.
4. Preserve unrelated user changes. Never run destructive Git commands, reset databases, delete content, or force-push without explicit authorization.

## 1. Product and hard MVP scope

The backend provides a **curated technical knowledge catalog** and persisted recall/review progress, not a clone of official documentation.

MVP: **30–50 validated JavaScript / Event Loop / Promises Markdown questions**, taxonomy, content validation/index, REST reads, local single profile, grade review via Py-FSRS, due queue, basic fact-based statistics, versioned OpenAPI.

**P1, do not implement unasked:** full quizzes, wrong-answer queue, sprint planning, chat-export import and editing workflow, search expansion.

**P2, do not implement unasked:** LLM evaluation/mock interview, offline sync, multi-user cloud auth, runnable code sandbox, semantic vector search.

No Redis, Celery, message broker, RAG, GraphQL, microservices or Kubernetes in the MVP unless a concrete requirement justifies them.

## 2. Ownership and two-repository rule

There are exactly **two independent Git repositories**:

- This backend owns Markdown + YAML/JSON content, question IDs, domain rules, FSRS, PostgreSQL progress, attempts, statistics, OpenAPI and import tooling.
- `interview-hub-frontend` owns the Next.js UI, state of answer reveal, navigation, accessible presentation and API usage.

No monorepo/workspace, shared source package, frontend source copied into backend, or Git submodule dependency. Backend must not modify the frontend repo automatically.

**Published educational explanations do not belong in PostgreSQL.** Git-managed files are the sole canonical content source. PostgreSQL stores **dynamic** profile/review/session state, not replicated Markdown bodies. Backend serves content through a stable REST API; frontend does not inspect this repo's filesystem.

## 3. Stack and boundaries

Use **Python, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL and Py-FSRS**. Dependency management: `uv` + pinned `uv.lock`. Quality: Ruff, mypy, pytest, HTTP/contract tests. Pin compatible versions when creating the project; don't casually auto-upgrade to `latest`.

Architecture: **modular monolith + pragmatic Hexagonal (Ports & Adapters)**. Use ports when isolating a real boundary (content repository, review persistence, scheduling, future importer/LLM). Avoid ports for trivial helpers.

```text
app/
  api/v1/                    # routers (tracks, topics, questions, reviews, statistics)
  api/schemas/               # Pydantic request/response models, API error mapping
  domain/content/            # canonical entities and ports
  domain/study/              # review domain, rules, persistence port
  application/content/       # use cases (list/get)
  application/study/         # grade review, due queue
  application/statistics/    # overview use case
  infrastructure/content/    # file parser, index, ContentRepository adapter
  infrastructure/db/         # SQLAlchemy models, sessions, adapters
  infrastructure/scheduler/  # Py-FSRS adapter
  core/                      # configuration, logging, errors
  composition.py             # dependency wiring
content/
  taxonomy/                  # tracks.yaml, topics.yaml, concepts.yaml
  questions/                 # Markdown, one stable ID per question
  quizzes/                   # P1 JSON/YAML assessments
  aliases.yaml               # retired/merged ID mapping
alembic/
scripts/                       # lint_content, build_content_index, export_openapi
tests/                         # unit, integration, contract, fixtures
docs/
```

Dependency constraints:

- `domain` imports **no** FastAPI, SQLAlchemy, Pydantic HTTP schema, filesystem adapter or framework code.
- `application` orchestrates domain operations and speaks through domain ports; no `Session` or ORM model leaks into use cases.
- `infrastructure` implements ports and performs I/O, DB and scheduler integration.
- `api` validates/serializes transport and delegates to application; never implement FSRS, parsing or transactions inside route handlers.
- Wire concrete dependencies in `composition.py` or a dedicated dependency factory.

## 4. Content-as-code rules

Question files are Markdown with YAML frontmatter. Canonical examples belong under `content/questions/<topic>/.../*.md`; **location is not identity**.

Minimum frontmatter for `published`:

```yaml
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
---
```

Required Markdown headings in published cards:

```markdown
## Quick Answer
## Standard Answer
```

Optional headings: `## Deep Dive`, `## Code Examples`, `## Senior Notes`, `## Pitfalls`. Extra supported metadata may include `tags`, `prerequisites`, `source_references`, `technology_version`, `last_verified_at`, `previously_difficult` according to the project content schema. Do not invent conflicting fields or headings. Long explanations and fenced examples go in Markdown body, not YAML.

Content quality and safety rules:

- `id` is **immutable** and globally unique. Renaming/moving a file preserves its ID. A major conceptual replacement deserves a **new** ID, not overwriting an old meaning.
- Increment `content_revision` for substantive answer changes. `draft → review → published → archived` is the publication lifecycle; only `published` goes to normal catalog API.
- `topic_id`, `concept_id`, prerequisites, aliases and cross references must resolve; reject duplicates and prerequisite cycles.
- Publish accurate, **short first** explanations (Quick usually 2–5 sentences), one clear standard explanation, useful code examples and source links. Never fill cards with a rewritten official manual.
- Prefer authoritative vendor/runtime documentation. Record relevant runtime/version caveats. Don't blindly trust imported AI text.
- Raw HTML, MDX, `<script>`, iframe/embed and runnable snippets are prohibited. Examples are **display-only**.
- Never commit unreviewed AI-generated content directly as `published`. Flag uncertain facts for human verification.
- When merging/removing questions, preserve aliases/archive and provide a mapping strategy for historical `question_id` values.

Index pipeline: **scan → parse frontmatter and recognized sections → validate with Pydantic → validate references → build in-memory index at startup/build**. Do not parse every Markdown file on each HTTP request. External-link reachability checks belong to a separate nonblocking task; no fragile network dependency in standard builds.

## 5. Database and learning state

Use PostgreSQL for **profile settings, FSRS review states, immutable review events and study sessions**. Canonical MVP entities:

- `study_profiles` (seed one local profile);
- `review_states` unique `(profile_id, question_id)` containing a versioned serialized FSRS card and `due_at`;
- `review_events` unique `(profile_id, request_id)` with `question_id`, `rating`, `reviewed_at`, before/after state and `content_revision`;
- `study_sessions`, `study_session_items`, `profile_settings`.

`question_id` is a stable string referencing Git content, **not** a foreign key to a SQL `questions` table. Use Alembic migrations for persistent schema changes; never rely on `create_all()` as production migration logic. Never edit already-applied migrations in place except during an explicitly agreed pre-release reset.

Store UTC timezone-aware timestamps and convert to selected timezone only at presentation boundaries. Scheduler settings/version and serialized card schema must be recorded so Py-FSRS changes can be tested safely. **Do not hand-implement an alternative FSRS algorithm.**

Self-rating (`again`/`hard`/`good`/`easy`) measures recall and drives scheduling. Quiz correctness, if added later, is a **different** signal. Never silently count one answer twice or synthesize fake mastery/readiness metrics.

## 6. GradeReview invariant and concurrency

Operation `POST /api/v1/reviews/grade` accepts `{ questionId, rating, requestId }` with an externally generated UUID `requestId`.

Required semantics:

1. Validate request and published/aliased question; resolve local profile.
2. Begin a DB transaction and lock the existing `study_profiles` row (`SELECT ... FOR UPDATE`) for the local single-user MVP. This serializes grading even when the review-state row does not exist yet.
3. Check for an existing event `(profile_id, request_id)` under that lock. For an identical payload, return the originally persisted response without recomputing FSRS; reuse with a different payload returns 409. Load or safely initialize the review state.
4. Invoke pinned Py-FSRS adapter exactly once for the new rating.
5. Persist new state and event **atomically**; commit; return next due timestamp and reviewEventId.
6. On any failure rollback, preserve prior state, return a structured error and keep the same request ID retry-safe.

Prevent both **duplicate retries** and **lost updates** from parallel distinct requests. Define either row-lock or optimistic-version strategy and cover it with concurrent integration tests. Treat transaction-safety as a release blocker, not an optional improvement.

## 7. REST contract and documentation

Base path `/api/v1`, with separate `GET /healthz`. Wire responses are `camelCase` JSON; datetime strings include offsets; UUIDs serialized as strings.

MVP:

```text
GET  /api/v1/tracks
GET  /api/v1/topics
GET  /api/v1/topics/{slug}
GET  /api/v1/questions
GET  /api/v1/questions/{id}
GET  /api/v1/reviews/due
POST /api/v1/reviews/grade
GET  /api/v1/statistics/overview
```

Errors: `{ "error": { "code": "...", "message": "...", "details": ... }, "requestId": "..." }`. Keep `operationId`s and schema naming stable. Choose and document bounded pagination parameters before frontend depends on them. Do not add undocumented endpoints or break current OpenAPI unexpectedly.

**Backend is the contract authority.** On changing a request/response:

1. Update Pydantic schema, route and behavioral/contract tests.
2. Re-export versioned OpenAPI JSON and review semantic diff.
3. Document changed fields, examples, errors, compatibility and consumer impact.
4. Explain that frontend needs to update its pinned OpenAPI snapshot and regenerate types; **do not edit the other repo** without explicit separate permission.
5. For breaking changes require explicit versioning (`/api/v2`) or a coordinated compatibility window.

Do not expose quiz `answerKey` in pre-submission endpoints. Do not leak private content or exception internals in errors/logs.

## 8. Imports and private data (P1)

A future importer may parse ChatGPT exports **only from explicitly selected technical conversations**. Default to excluding personal/nontechnical data. Raw ZIP/JSON archives and LLM prompts are confidential:

- never commit archive files, raw transcripts, secrets or private identifiers to Git;
- never log raw private messages or send them to an external LLM without explicit authorization;
- process locally when possible, use transient staging, document retention/deletion;
- preserve source lineage hashes/IDs for deduplication without publishing raw transcripts;
- generate `draft` files first, require human editorial review and authoritative verification before `published`;
- repeated import must be idempotent, and renamed questions must not lose past progress.

No chat import pipeline is required for MVP; manual curated seed or a controlled one-off script is sufficient.

## 9. Security, configuration, tests

- Local MVP is **single-user**, not a production authentication model. Bind API to `127.0.0.1` by default. Configure exact development CORS origins; no wildcard credentialed CORS.
- If asked to expose to internet, stop and propose authentication, authorization, rate limits and secret management **before** deploying. A local seed profile must never become a public identity bypass.
- Configuration via validated environment variables; commit `.env.example`, never `.env`, keys or passwords. DB should not be publicly exposed by default.
- Logs: request correlation ID and structured error codes; do not dump response bodies, imported chats or LLM requests.
- Content file paths must not come directly from untrusted URL/query strings. Look up IDs via the validated content index to prevent traversal.
- No runtime execution of user-supplied JS/Python; code fences are text data.

Required tests for relevant changes:

- content validation (unknown fields/sections, bad IDs, duplicates, broken links, references, cycles, archival);
- index building and published-only visibility;
- application/domain use cases without I/O via fake ports;
- FSRS adapter against version-pinned fixtures and boundary timestamps;
- double-submit idempotency, concurrent independent reviews, first-card race and rollback;
- due queue, empty/no-data statistics, UTC/timezone handling;
- FastAPI contract/error shape, Pydantic camelCase aliases, CORS and pagination.

Suggested baseline commands **after verifying scripts are present**:

```bash
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run python scripts/lint_content.py
uv run python scripts/build_content_index.py
uv run pytest
uv run python scripts/export_openapi.py
```

Integration tests should run against isolated PostgreSQL, not the user's development DB. Use `uv run alembic upgrade head` for managed schema setup only after checking the target connection/database. Ensure CI checks OpenAPI schema drift. Do not call an absent script successful.

## 10. Code documentation and quality rules

- Make modules small and explicit. Add comments to explain difficult business decisions and concurrency guarantees, not obvious Python statements.
- For nontrivial public domain/application methods, document inputs, outputs, errors, invariants and side effects, or link to `docs/architecture.md` / an ADR.
- Prefer type hints throughout; keep Pydantic transport schemas separate from domain types and SQLAlchemy persistence models.
- Document content format changes in `docs/content-format.md` and API changes in `docs/openapi-policy.md`/OpenAPI. Write an ADR for changes to persistence, content identity or scheduler policy.
- Avoid N+1 DB calls, unbounded list endpoints, network access in synchronous CI checks, and unnecessary dependencies.
- Never regenerate/replace entire content directories for a one-question edit. Keep diffs reviewable.

## 11. Agent workflow and definition of done

1. Inspect `git status`, current code, interfaces, migrations, fixtures, tests and docs.
2. Describe a short plan for any nontrivial change and assess API/data migration impact.
3. Implement the minimum coherent vertical change; avoid unrequested P1/P2 features.
4. Add tests for happy path, errors and concurrency/idempotency when state changes.
5. Run applicable lint/type/test/content/OpenAPI checks; inspect resulting diff, migrations and changed schema.
6. Report: **files changed, behavior, database or OpenAPI impact, checks actually run, failures/unrun checks, frontend follow-up**.

Do not claim passing tests you did not run. A change is done only when its invariants hold, relevant content passes validation, persistence is migration-safe, and the API remains compatible or has an approved migration plan.
