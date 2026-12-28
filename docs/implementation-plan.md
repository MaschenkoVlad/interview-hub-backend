# Interview Hub Backend — Implementation Plan

> **Repository:** `interview-hub-backend` — independent Git repository, not a monorepo.  
> **Stack:** Python · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL · Py-FSRS.  
> **Version:** 1.0 · 2026-12-11 · **Status:** B-01 implemented; B-02 schemas/docs/tests implemented (2026-12-21), pilot human editorial approval pending; B-03 implemented (2026-12-22); B-04 implemented (2026-12-26); B-05 content and technical checks implemented (2026-12-26), human review/publication pending; B-06 implemented (2026-12-26); B-07 implemented (2026-12-27, Gate G3 verified); B-08 implemented (2026-12-27); B-09 implemented (2026-12-27); B-10 and later tasks remain planned.
>
> **Related documents:** `AGENTS.md`, `docs/prd.md`, `docs/architecture.md`, `docs/openapi-policy.md`, and `docs/content-format.md`.

## 0. Purpose and boundaries

Build an API for a **small, curated collection of verified technical questions** stored in Git (`.md` with YAML/JSON), with spaced-repetition and analytics state persisted to PostgreSQL. Next.js remains a separate repository and never directly accesses Backend `content/` or its database.

**Core MVP flow:** retrieve catalog → retrieve published question → grade recall `again/hard/good/easy` → atomically store FSRS/ReviewEvent → obtain due queue and statistics.

**Not permitted in MVP without separate approval:** SQL `questions` table duplicating Markdown content; multi-user auth/public deployment; quizzes, Sprint, AI assessment, full chat import, offline sync, Redis/Celery/RAG/vector DB/microservices, or execution of code snippets. Start with 3–5 verified Markdown cards; reach 30–50 by MVP release.

### AI agent workflow requirements

1. Read `AGENTS.md`, current docs, target task, `git status`, actual code and tests. Never assume files in this plan already exist.
2. Implement **one `B-xx` task per iteration/PR**. Stay inside MVP scope and never modify the FE repository.
3. Explain API/content/schema impact and update relevant docs when changing a contract; record major design decisions in ADRs.
4. Run applicable tests and report actual outcomes; list anything not checked. Never perform destructive Git or data operations without authorization.

## 1. Dependency map and deliverables

```text
B-01 Bootstrap ──> B-02 Content model ──> B-03 Parser/index ──> B-04 Catalog API/OpenAPI ──> B-05 Seed
       │                                                               │
       └─────────────> B-06 Database foundation ──> B-07 GradeReview ──> B-08 Due & Stats
                                                                           │
                                                B-05 + B-08 ────────────────> B-09 Quality
                                                                               │
                                                                            B-10 Release
```

Critical FE handoffs: **B-04** provides catalog OpenAPI artifact and agreed DTOs; **B-07/B-08** provide implemented review endpoints and updated OpenAPI. Exported `openapi.json` and a breaking/nonbreaking change summary are mandatory contract milestone outputs.

## 2. P0 tasks

### B-01 — Bootstrap and local infrastructure

**Dependencies:** none. **Outcome:** working FastAPI skeleton, managed local DB environment, and test foundation.

**Subtasks**
- [x] Initialize an independent Git repository, `uv`, `pyproject.toml`, pinned dependencies + `uv.lock`, and explicit Python version policy; add `.gitignore` entries for raw exports, `.env`, local data, and coverage reports.
- [x] Introduce only necessary `app/api/v1`, `domain`, `application`, `infrastructure`, `core`, and `composition.py` files for a minimal application.
- [x] Add `GET /healthz`, request/correlation ID middleware, safe logging, and a consistent basic error envelope.
- [x] Provide `.env.example` for local `127.0.0.1:8000` with exact `CORS_ALLOWED_ORIGINS` for `localhost:3000` and `127.0.0.1:3000`; validate configuration on startup.
- [x] Add a Backend-only `compose.yaml` with PostgreSQL bound to loopback, optional Dockerfile where needed, and startup instructions that require no Frontend.
- [x] Configure Ruff, mypy, pytest/HTTPX and initial GitHub Actions CI; document setup and checks in README.

**Acceptance:** health endpoint returns 200, invalid configuration fails fast, database is not public, Backend starts without FE, and a health API test passes. **Tests:** config/CORS/health/error smoke, lint and typing.

**B-01 verification (2026-12-21):** locked dependency installation and lock consistency
passed; Ruff lint/format and mypy passed; all 47 pytest cases passed. A real local
HTTP request returned 200 with `{"status":"ok"}` and `X-Request-ID`. Isolated
PostgreSQL 17.9 passed its healthcheck and SQL smoke check; its published port was
confirmed as `127.0.0.1:55432`. Test database storage was temporary and separate
from development data. GitHub Actions is configured but has not run remotely.
No B-01 blockers remain. No content model, SQL schema/migrations or frontend changes
were introduced; the OpenAPI snapshot covers health only. B-02 progress is recorded below.

### B-02 — Formal taxonomy and Markdown card schema

**Dependencies:** B-01. **Outcome:** one well-defined content format suitable for future automated card generation.

**Subtasks**
- [x] Document `Track → Topic → Concept → Question` in `docs/content-format.md`; role profiles must not duplicate canonical cards.
- [x] Define Pydantic models for `tracks.yaml`, `topics.yaml`, `concepts.yaml`, `aliases.yaml`, and question frontmatter.
- [x] Require `id`, `slug`, `title`, `topic_id`, `concept_id`, `difficulty`, `priority`, `estimated_minutes`, `status`, `content_revision`, `Quick Answer`, and `Standard Answer` for published cards. Make `Deep Dive`, `Code Examples`, `Senior Notes`, `Pitfalls`, tags and source references optional.
- [x] Specify allowed H2 sections, nested heading rules, fenced-code parsing, HTML/MDX policy, `draft/review/published/archived` statuses and revision semantics.
- [ ] Author 3–5 **editorially verified** JavaScript cards with code and authoritative sources. Never fabricate provenance claims about past chats.
- [x] Fix ID policy: `question_id` remains stable on file moves; a major change of meaning requires a new ID; deletion/merge requires alias/archive and history policy.

**Acceptance:** sample cards have predictable required fields; Quick and Standard are concise rather than copied documentation. **Tests:** positive/negative YAML fixtures, missing fields, invalid priority, duplicates.

**B-02 verification (2026-12-21):** Pydantic file schemas and local uniqueness
checks, canonical taxonomy, three complete JavaScript examples, content-format
documentation and ADR-BE-005 are implemented. PyYAML 6.0.3 was added only to test
dependencies; no existing dependency versions changed. `uv sync --frozen` and
`uv lock --check --offline` passed (uv 0.9.26 required execution outside the macOS
sandbox after a system-configuration panic). Ruff lint/format and `mypy app`
passed via `.venv/bin`; all **180 pytest cases passed**, including the unchanged
OpenAPI snapshot contract. The first run's URL-validation and test-assertion
failures were corrected before the successful final run.

**Open editorial gate:** three AI-authored cards have been fact-checked against
MDN/WHATWG and remain `review`; no human approval is claimed. The editorial
subtask above is deliberately unchecked until a human reviews the actual cards
and records approval. Links and verification scope are in
[content-format.md](content-format.md#pilot-cards-and-review-record). There are no
remaining technical blockers. No snippets were executed and no private chats
were imported.

No database/migration, API/OpenAPI or frontend changes are required. Production
Markdown parsing, cross-file references/cycles, content lint/index scripts and
published-only catalog loading were still unimplemented **B-03** work at that point;
those absent scripts were not run. No database checks were needed for this file-schema-only
stage. GitHub Actions had not been run remotely. B-03 implementation is recorded below.

### B-03 — Content parser, linter, and in-memory index

**Dependencies:** B-02. **Outcome:** safe, deterministic catalog loading once per build/startup.

**Subtasks**
- [x] Implement `FileContentRepository` behind the `ContentRepository` port; `domain` must perform no FastAPI/ORM/filesystem I/O.
- [x] Parse YAML frontmatter and Markdown sections correctly, including `##` inside fenced code. Validate with Pydantic and preserve `source_references` and `last_verified_at`.
- [x] Validate `topic_id`, `concept_id`, prerequisites, aliases, graph cycles and ID/slug collisions; exclude draft/archived content from public index.
- [x] Build cached read-only `byId / byTopic / byTrack` indexes at startup/build; never scan full filesystem from each HTTP request handler.
- [x] Add `scripts/lint_content.py` and `scripts/build_content_index.py`, returning nonzero exit codes on errors. Do not request external HTTP links in mandatory CI.
- [x] Never accept filesystem paths from client input; look up validated IDs only.

**Acceptance:** moving `.md` does not affect lookup by ID; unpublished content stays hidden; invalid cards fail content build. **Tests:** code-fence headings, duplicates, broken links, dependency cycles, aliases, archived status, traversal attempts.

**B-03 verification (2026-12-22):** implemented immutable domain entities and the
`ContentRepository` port, strict YAML/Markdown parsing, complete reference and
cycle validation, published-only indexes and the file adapter. The FastAPI
lifespan builds once per startup; invalid content prevents startup without
printing content or traceback details. Local CLI commands provide safe diagnostics
and nonzero error exits; CI now invokes both commands. README, architecture and
content-format documentation describe the implemented behavior and syntax limits.

PyYAML 6.0.3 moved from test to runtime dependencies; markdown-it-py 4.0.0 and
types-PyYAML 6.0.12.20250915 were added with their locked dependencies. Existing
package versions were preserved. `uv sync --frozen` and
`uv lock --check --offline` passed using uv 0.9.26 from the local tool directory;
uv needed approved access to its cache outside the sandbox. Ruff lint/format,
`mypy app`, both content scripts and all **341 pytest cases** passed via
`.venv/bin`, including the unchanged OpenAPI contract. Initial typing/formatting
issues and one collision-test fixture were corrected before the final run.

There are **no B-03 technical blockers or unfinished subtasks**. The three pilot
cards remain `review`; their B-02 human editorial gate is still open, so the
validated public index correctly contains zero questions. No canonical content
was published or modified, and the supplied React PDF was unnecessary for this
infrastructure step. No snippets were executed or external source URLs fetched
by builds/tests.

No DB schema/migration or HTTP/OpenAPI contract changed; no frontend follow-up is
needed. Database checks were not needed for this file-only stage. GitHub Actions
has not run remotely. The catalog OpenAPI export script belongs to B-04 and was
not created or run. **B-04 had not started at that checkpoint.**

### B-04 — Read-only REST API and OpenAPI contract freeze (Gate G1)

**Dependencies:** B-03. **Outcome:** usable catalog plus published API contract for Frontend.

**Subtasks**
- [x] Add application-backed `GET /api/v1/tracks`, `/topics`, `/topics/{slug}`, `/questions`, `/questions/{id}`.
- [x] Set camelCase JSON aliases, stable `operationId`, response schemas, UTC timestamps and unified `{error:{code,message,details?},requestId}` shape.
- [x] Fix **offset + limit** pagination for `GET /questions`, bounded maximum limit, deterministic sorting and a paginated response DTO; document all exact shapes in OpenAPI.
- [x] Return an empty list for no results, 404 for unknown IDs, and never expose `draft/archived` as published.
- [x] Add `scripts/export_openapi.py`, deterministic schema/diff check, `docs/openapi-policy.md`, and a versioned OpenAPI artifact.
- [x] Handoff a **specific pinned schema version** to the FE owner without editing the FE repository.

**Acceptance:** real curl/httpx calls return catalogs/cards and generated TS compiles from OpenAPI; pagination, errors and field names require no guesswork. **Tests:** schema, parameters, 200/404/422, camelCase, operation IDs, CORS, response DTO.

**B-04 verification (2026-12-26):** implemented the five read-only catalog routes
over application queries and the existing content port. All lists are bounded
(`offset >= 0`, default `limit=20`, maximum 100), with ascending ID ordering,
intersected filters and pre-pagination totals. Topic priority derives from
published-question priority; it does not reinterpret track weights. Detail
responses preserve inert Markdown, sources and revision metadata. Aliases return
canonical published IDs; unknown and unpublished detail requests share safe 404s.
Validation uses the established 422 envelope and errors retain CORS/correlation.
No datetime fields were needed: `lastVerifiedAt` remains an editorial date;
existing UTC log timestamps are covered by regression tests.

The frontend handoff is **[OpenAPI v0.2.0](openapi/v0.2.0.json)** and
[its consumer policy](openapi-policy.md). Export/check is deterministic and
independent of environment/content/startup. CI checks drift; semantic regression
tests preserve every v0.1.0 path/schema. The five new catalog paths are additive,
with no breaking bootstrap changes. The frontend owner must pin this artifact
and regenerate types in its own repository; that adoption is a separate action.

Local checks: Ruff lint/format, `mypy app`, content lint/index, OpenAPI export/check,
and **398 pytest cases**, including httpx-backed HTTP contract tests. Generated
types from `openapi-typescript@7.6.1` plus the compile-only consumer pass
`typescript@5.7.3 --strict --noEmit`. Node tools were installed only in a temporary
directory (npm network access needed sandbox approval); Python dependencies and
`uv.lock` are unchanged. Checks used the existing `.venv/bin` tools; no dependency
resync or database checks were needed. GitHub Actions was not run remotely.

There are **no unfinished B-04 technical subtasks or blockers**. The three
canonical cards remain `review`, awaiting the existing B-02 human editorial gate;
the public question catalog is therefore correctly empty. Published HTTP behavior
is tested against isolated copies only. No canonical content, database schema,
migrations, frontend files or B-05 tasks were changed. **B-05 had not started at that checkpoint.**

### B-05 — Content pilot → 30–50 verified cards

**Dependencies:** B-02 through B-04. **Outcome:** focused, useful material for rapid review.

**Subtasks**
- [x] Expand curated content from 3–5 to 30–50 JavaScript / Event Loop / Promises cards.
- [x] Each card has one concrete question, a Quick answer (typically 2–5 sentences), a Standard explanation, useful code/edge case when relevant, optional Deep Dive.
- [x] Deduplicate near-identical questions while retaining genuinely distinct edge cases. `previously_difficult` marks historical context, not current failures.
- [x] Verify runtime/version details and official documentation; avoid copying lengthy copyrighted passages.
- [ ] Publish only after editorial review. No automatic publishing of AI drafts and no raw private-chat imports.

**Acceptance:** all 30–50 cards pass lint, give technically correct answers, and work within 10–20-minute sessions. **Tests:** content lint, duplicate detection and sampled manual technical review.

**B-05 verification (2026-12-26):** prepared **33 cards** (10 Event Loop,
23 Promises/async-await), adding 30 new IDs and six concepts to the existing two
topics. Original card bodies, IDs, revisions and verification dates are preserved;
their sources were rechecked in the batch record. New cards record their runtime
scope and source-check date. All cards have concise Quick/Standard answers and
display-only examples. No private chat imports or invented historical difficulty
flags were used. No existing cards were merged or retired.

The [review inventory](b05-content-review.md) links every card and its sources,
documents distinct learning objectives and agent technical spot checks, and
provides seven static selections of 12–15 estimated minutes. These are documentation
examples, not a session/planning feature. Factual checks used MDN, WHATWG HTML
and Node.js documentation; JavaScript examples were not executed.

Corpus tests use the production parser and check complete fields, references,
runtime/source metadata and exact normalized text duplicates. Existing focused
tests use the three-card subset. A new integration test simulates publication
only in a temporary copy, validates all published references and retrieves all
33 details plus paginated lists through FastAPI.

Local checks passed: Ruff lint/format, `mypy app`, content lint/index, OpenAPI
drift check and **429 pytest cases**. Initial Ruff formatting findings were fixed.
Checks used existing `.venv/bin` tools; dependencies and `uv.lock` are unchanged.
No DB checks, remote CI or new TypeScript generation were needed/run.

**Remaining acceptance blocker:** human editorial review and publication of
the actual cards. All **33 remain `review`, with 0 published**; source verification
and test-only publication do not constitute human approval. The final subtask
and B-02's original editorial gate remain unchecked. Approval must record the
reviewed IDs/revisions before changing their canonical publication status.
There are no known technical test failures.

**Editorial review deferred to B-10 (2026-12-26):** human approval/publication
remains open in B-05 but does not block B-06 through B-09 development. Those
stages use isolated published fixtures for tests; canonical cards remain `review`.
Close the editorial gate during B-10, before real-catalog E2E acceptance and
release. This scheduling change does not authorize starting the next task.

No database, migration, content-format schema or HTTP/OpenAPI contract changes;
OpenAPI remains **v0.2.0**. No frontend regeneration or repository edits are needed.
**B-06 had not started at that checkpoint.**

### B-06 — SQL schema, migrations, and local profile

**Dependencies:** B-01. **Outcome:** PostgreSQL persists learning state, not card text.

**Subtasks**
- [x] Implement SQLAlchemy 2 async repositories and Alembic migrations with timezone-aware UTC timestamps.
- [x] Add `study_profiles` (one seeded local profile), `review_states` PK `(profile_id,question_id)`, `review_events` UNIQUE `(profile_id,request_id)`, `study_sessions`/`study_session_items` and optional MVP `profile_settings`.
- [x] Persist FSRS state with `scheduler_version`, versioned serialization and `due_at`. Review events are immutable and include `content_revision`, before and after state.
- [x] Add indexes on due and reviewed times and foreign keys only to profiles. Do not create an SQL Questions content table.
- [x] Document how to apply migrations to an **explicitly selected local DB**; never drop/reset or modify an unfamiliar database without permission.
- [x] Isolate integration tests in an ephemeral/test database, never development data.

**Acceptance:** migrations build a fresh database; repeated `upgrade head` is safe; local profile seed is idempotent. **Tests:** clean migration, constraints, timezone, unique keys.

**B-06 verification (2026-12-26):** implemented domain persistence values/ports,
SQLAlchemy async profile/progress repositories and a transaction-scoped unit of
work. Composition owns a lazy engine and disposes it on shutdown; catalog/health
still work without a running database. `0001_learning_state` creates five learning
tables, due/review-time indexes, composite/unique keys and the stable local UTC
profile. No SQL content table or startup `create_all()` is used.

State persists the opaque card, scheduler parameters/version, serialization
version and UTC timestamps. Immutable events retain complete versioned
before/after snapshots and content revision; PostgreSQL rejects their UPDATE,
DELETE and TRUNCATE. Tests verify old events survive current-state changes,
unique-key failure rolls back related writes, and concurrent conflicting
transactions leave only the winning state/event.

[ADR-BE-003](adr/003-progress-persistence.md) documents the schema and boundaries.
The optional `profile_settings` table is deferred; timezone resides on the profile.
Per the explicit B-06 constraint, FKs point only to profiles; session-item UUID
references require validation in any future session write use case. B-06 adds
session storage only, with no session workflow/API. `save_state` requires serialized
callers; Py-FSRS, profile locking and grading retry semantics remain B-07 work.

Alembic CLI requires `-x database=<name>` matching a verified loopback
`DATABASE_URL`. The [README](../README.md) documents migration and test commands.
`compose.test.yaml` uses PostgreSQL **17.9**, tmpfs and `127.0.0.1:55436`; SQL tests
use only an explicit `TEST_DATABASE_ADMIN_URL` and create/drop UUID-named databases.
Fresh upgrade, repeated upgrade/seed preservation, CLI target selection,
downgrade/re-upgrade on disposable databases and Alembic metadata drift all pass.
CI now runs the PostgreSQL suite separately after starting that test server.

Checks passed: locked dependency sync and offline lock consistency; Ruff
lint/format; `mypy app`; content lint/index; OpenAPI drift check; **469 pytest
cases, including 29 PostgreSQL cases, with no skips**. SQLAlchemy **2.0.48**,
Alembic **1.18.4**, asyncpg **0.31.0** and their dependencies were added; existing
package versions were preserved. Existing AnyIO **4.12.1** is now an explicit
test dependency. Python checks used `.venv/bin`; uv **0.9.26** used the local tool
directory. Initial Ruff findings were fixed. Sandbox restrictions on uv/Docker
and local TCP required approved execution outside the sandbox; the complete
SQL suite then passed against the isolated server. GitHub Actions was not run
remotely, and no migration was applied to the development database.

There are **no unfinished mandatory B-06 items or technical blockers**. The
existing B-05 human editorial gate remains open, with 33 `review` cards and no
publication changes. HTTP/OpenAPI stays **v0.2.0** without semantic changes;
no frontend update or type regeneration is required. **At that B-06 checkpoint, B-07 had not started.**

### B-07 — Py-FSRS and atomic GradeReview (Gate G3)

**Dependencies:** B-03 and B-06. **Outcome:** correct, durable recording of recall grades.

**Subtasks**
- [x] Add `ReviewScheduler` port and `PyFsrsScheduler` adapter using a **pinned library version**. Cover Card serialization and scheduler parameters with fixed fixtures.
- [x] Implement a `GradeReview` application use case rather than logic embedded in a FastAPI route. Request `{questionId, rating, requestId(UUID)}`; response `{questionId,rating,reviewedAt,nextDueAt,reviewEventId}`.
- [x] Validate the published/aliased question and profile; reject unknown/archived IDs according to content policy.
- [x] **Recommended simple single-user concurrency policy:** acquire `SELECT ... FOR UPDATE` on the `study_profiles` row **inside the transaction**, before checking `requestId` or updating the card. This serializes grades for the local profile and handles the first review when `review_states` has no row. A later per-card locking strategy requires an ADR. Retain DB unique constraints as defense in depth.
- [x] Under the same lock, check `(profile_id,request_id)` first. For an identical retry return the **original persisted response** without recalculating; for the same UUID and different payload return 409.
- [x] Calculate FSRS **once per new grade**, atomically store state and event, then commit; exceptions rollback. Never return success before commit.
- [x] Expose `POST /api/v1/reviews/grade`, OpenAPI DTOs, normalized errors and correlation IDs.

**Acceptance:** duplicate submissions do not alter due dates or add events; concurrent independent grades for one card are both applied in a serial order; initial review state is not lost; rollback leaves no partial writes. **Tests:** new card, all four ratings, idempotency, UUID conflict, concurrent different UUIDs, concurrent first review, injected rollback, fixed-clock dates.

**B-07 verification (2026-12-27 / Gate G3):** implemented the domain
`ReviewScheduler` port, pinned **fsrs 6.3.4** adapter, `GradeReview` application
use case and thin `POST /api/v1/reviews/grade` transport. Composition wires the
content snapshot, database unit of work and scheduler. Native Card/settings JSON,
codec/library versions and fixed-history regression fixtures preserve scheduling
policy across storage/restart. Unsupported/corrupt state and backwards clocks
fail without silently resetting history. Policy and tradeoffs are documented in
[ADR-BE-004](adr/004-fsrs-transactional-grading.md).

Grading locks the seeded profile with `SELECT ... FOR UPDATE` inside an explicit
READ COMMITTED transaction, before event/state reads. Equal canonical question
ID/rating retries return the original persisted result without scheduling;
conflicting UUIDs return 409. Aliases use canonical state without migrating old
history. New grades sample UTC time under the lock, schedule once, write state
and event atomically, and return only after COMMIT. The API normalizes 404/409/422/
503/500 errors, retains correlation IDs and enables POST preflights only for the
configured origins, with credentials disabled.

Changes are in `app/domain/study`, `app/application/study`,
`app/infrastructure/{db,scheduler}`, review schemas/routes and composition;
`pyproject.toml`/`uv.lock`; unit/HTTP/PostgreSQL tests, scheduler fixtures and the
TypeScript contract consumer; README, architecture, API policy and this plan.
There is **no database migration or content change**. Existing package pins are
unchanged; only fsrs was added. No development database was migrated or queried.

Checks passed: locked dependency sync and offline lock consistency; Ruff lint/
format; `mypy app`; content lint/index (**33 review cards, 0 published**); OpenAPI
export/drift and semantic compatibility checks; **568 pytest cases including 49
PostgreSQL cases, with no skips**. Concurrent tests observe actual sessions waiting
on the profile lock, then verify both state transitions or one idempotent event.
Rollback tests inject failures before/after event insertion and at PostgreSQL
COMMIT. HTTP tests exercise real wiring and retry after rollback. Generated
TypeScript with openapi-typescript **7.6.1** compiles using TypeScript **5.7.3**
for both catalog and grading consumers.

Checks used `.venv/bin` and the local uv **0.9.26** tool. Sandbox restrictions
required approved execution for uv, Docker and test-server TCP access. Initial
findings (native decoder's missing-step default, Ruff formatting, duplicate test
module names and the previous GET-only CORS expectation) were corrected before
the final passing run. Remote GitHub Actions and separate frontend tests were not
run. Integration databases were isolated per test; the dedicated test container
was stopped after validation.

The additive [OpenAPI v0.3.0](openapi/v0.3.0.json) introduces only the grade path
and three schemas; all prior paths/schemas and v0.1.0/v0.2.0 artifacts remain
unchanged. [API policy](openapi-policy.md) records examples, errors, retry/alias
semantics and compatibility. Frontend follow-up: update its pinned snapshot to
v0.3.0, regenerate types and preserve the body UUID across retries. No frontend
repository was edited.

**No unfinished mandatory B-07 items or technical blockers remain.** The existing
B-05/B-10 human editorial/publication gate is still open. **At that B-07 checkpoint,
B-08 had not started**; no due queue, statistics, settings or session workflow was added.

### B-08 — Due queue and honest statistics

**Dependencies:** B-07. **Outcome:** current review and Dashboard data.

**Subtasks**
- [x] Implement `GET /api/v1/reviews/due` as `due_at <= now` for the local profile, with bounded pagination and stable ordering.
- [x] It is correct for due to be empty before any grading; **new cards** are discovered through the catalog and are not automatically labeled overdue.
- [x] Provide `GET /api/v1/statistics/overview`: saved attempts, rating distribution, coverage from distinct reviewed `questionId` / currently published cards, and due count. Use only DB + current content index.
- [x] Never interpret FSRS self-ratings as quiz correctness or generate ungrounded readiness/mastery scores.
- [x] Test date boundaries, UTC and profile timezones, empty states, retired IDs, and changes to the published-card count.
- [x] Publish updated OpenAPI artifact and FE handoff notes.

**Acceptance:** a grade creates one event reflected in stats; due items appear at the correct time; restart does not lose queue/history. **Tests:** boundary at `now`, empty state, coverage (unseen/new/archive), off-by-one, HTTP response shape.

**B-08 verification (2026-12-27):** implemented `ListDueReviews` and
`GetStatisticsOverview` through content/persistence ports, SQL read projections,
thin GET routes, camelCase DTOs and composition wiring. Due applies exact
published-ID visibility before bounded pagination, sorts `(due_at, question_id)`
ascending and includes equality at server time. One SQL statement keeps page and
total consistent, including past-end pages. New cards never create due states.

Overview aggregates all saved local-profile attempts and four rating counts,
distinct reviewed IDs intersecting current publication, and matching due count.
Coverage is a fraction in `[0,1]`, null for zero published cards. Retired/missing/
alias-source history remains in attempts/ratings without transferring states or
coverage to replacement IDs. Reads do not lock the profile, invoke FSRS, write
progress or parse files. UTC instant comparisons are independent of profile
timezone; missing seed is 503 and database errors remain safe 500s.

Changed files cover `app/application/{study,statistics}`, domain read values/ports,
SQL repositories, API schemas/routes/dependencies and composition/version;
unit/HTTP/PostgreSQL tests and a TypeScript consumer; README, architecture,
API policy and this plan. No migration, content, dependency or lockfile changes.
The development database and frontend repository were not accessed or modified.

Checks passed: Ruff lint/format, `mypy app`, content lint/index (**33 review cards,
0 published**), OpenAPI export/drift and semantic compatibility, **615 pytest cases**
(552 without PostgreSQL + 63 PostgreSQL; no skips). New coverage includes exact
and microsecond boundaries, midnight/DST, stable/past-end pagination, profile
isolation, empty histories/catalogs, archived/aliased IDs, publication changes,
revision/file moves, real HTTP grading/retry and app restart. Existing concurrency,
rollback and migration tests remain green. All three generated TypeScript
consumers compile with openapi-typescript **7.6.1** / TypeScript **5.7.3**.

Checks used existing `.venv/bin` and temporary pinned Node tools; no dependency
resync or new installs were needed. Ruff formatting findings were corrected.
Docker and test-server TCP access needed sandbox approval. Test databases were
isolated per case on the dedicated ephemeral server. Remote GitHub Actions and
separate frontend tests were not run.

The [OpenAPI v0.4.0 artifact](openapi/v0.4.0.json) adds two GET paths and five
schemas; every v0.1.0–v0.3.0 path/schema and historical artifact is unchanged.
[API policy](openapi-policy.md) documents shapes, examples, errors, live pagination,
coverage/alias semantics and consumer impact. Frontend follow-up: pin v0.4.0,
regenerate types, handle empty queues and nullable coverage.

**No unfinished B-08 subtasks or technical blockers remain.** The existing B-05/
B-10 human editorial gate is still open; canonical content was not published.
**At that B-08 checkpoint, B-09 had not started.**

### B-09 — Security, tests, CI, and quality gates

**Dependencies:** B-04 through B-08; B-05's prepared content and technical validation are sufficient here, with human approval/publication deferred to B-10. **Outcome:** Backend technically ready for two-service E2E.

**Subtasks**
- [x] Add domain/application unit tests with fake ports, SQL integration against isolated PostgreSQL, and API/contract tests.
- [x] CI: lockfile installation → Ruff/format → mypy → content lint/index → pytest unit/integration → OpenAPI drift check → build smoke.
- [x] Allow only configured CORS origins and bind loopback; no unauthenticated public-deployment bypass.
- [x] Log request ID, status and duration without private imported text, secrets or personal data.
- [x] Never execute JS/Python snippets, fetch arbitrary source URLs, disclose filesystem paths, or execute HTML/MDX content.
- [x] Update README: first run, env setup, standalone backend startup, migrations, test DB, basic backup/restore.
- [x] Where feasible, profile 50/500/2000-card fixtures; do not claim performance numbers without benchmarks.

**Acceptance:** all available gates pass without private archives or external LLM; errors are understandable and contract matches FE snapshot. **Tests:** security matrix, schema drift, migration/rollback.

**B-09 verification (2026-12-27):** retained and reran the fake-port use-case,
contract and isolated PostgreSQL suites; added architecture dependency checks
and security regressions for private extra-field names, path traversal,
untrusted-origin preflights, simple POST content types and inert source links/code.
The new privacy regressions failed first, exposing echoed unknown field names
in 422 locations. These names are now masked as `<extra>`; declared locations,
error codes and response schemas are preserved. Existing loopback binding,
strict JSON Content-Type, CORS and safe logging boundaries remain enforced.

CI now follows the specified gate order through a staged compilation and real
loopback HTTP launch smoke. The current host-Python runtime is tested without
adding a Docker API image. README covers existing setup/migrations/test isolation
plus private backups and restoration into a new empty database. Reproducible
50/500/2000-card synthetic benchmarks and a security/test matrix are recorded in
[the B-09 quality report](b09-quality-gates.md).

Passed: locked dependency sync and offline lock consistency; Ruff lint/format;
`mypy app`; content lint/index (**33 review cards, 0 published**); OpenAPI drift;
**633 pytest cases** (570 non-PostgreSQL + 63 PostgreSQL, no skips); staged build
smoke; synthetic benchmarks. A separate `pg_dump`/`pg_restore` drill on two fresh
test databases preserved profile settings, FSRS state, immutable event, original
UUID response and Alembic metadata. It left the development database untouched.

Sandbox cache/socket/Docker restrictions were resolved with approved execution;
initial regression and formatting findings were fixed. No dependency pins,
content files, migrations or OpenAPI artifacts changed. The API remains v0.4.0;
no new frontend regeneration is required. The 422 masking behavior is documented
in the API policy. No frontend repository was accessed or changed.

**No unfinished B-09 subtasks or known technical blockers remain.** Remote
GitHub Actions and actual frontend snapshot adoption/two-service E2E were not
run or verified. Existing B-02/B-05 human editorial approval remains open for
B-10. Canonical content was not published; **B-10 has not started**.

### B-10 — MVP integration and release readiness

**Dependencies:** B-05's prepared content, B-08, B-09 and FE F-08; close B-05's human editorial/publication gate during this stage before real-catalog E2E acceptance and release. **Outcome:** working end-to-end experience across separate Next.js and FastAPI projects.

**Subtasks**
- [ ] Complete the deferred B-05 human editorial review, record approved IDs/revisions, publish 30–50 approved cards with valid published references, rerun content lint/index, and close B-05's publication checkbox.
- [ ] Start PostgreSQL + FastAPI independently, start FE from its own repo, verify both OpenAPI artifact versions.
- [ ] Complete `topics → question → reveal → grade → due → statistics`, including refresh/restart, empty queue, cancel/retry, and 404.
- [ ] Reverify `requestId` retry semantics and concurrency through integration; coordinate compatible DTO changes if needed.
- [ ] Verify no unauthenticated/admin/API ports are publicly exposed by default.
- [ ] Write brief release notes covering API version, scheduler version, verified-card count, MVP limitations, and follow-up release plan.

**Acceptance:** the user can independently review JavaScript questions without rereading entire manuals; PRD MVP Definition of Done is satisfied, with no blocking issues.

## 3. P1/P2 backlog — strictly outside B-01…B-10

| ID | Priority | Future work | Dependency |
|---|---|---|---|
| B-11 | P1 | Quiz schema and API without answerKey leakage; objective correctness and wrong-answer queue | B-10 |
| B-12 | P1 | Deterministic Interview Sprint scheduler with role weights | B-10 |
| B-13 | P1 | Selected ChatGPT export → technical-only drafts → editorial review → Git publication | B-03, B-10 |
| B-14 | P1 | Search/version awareness; add separate search index only when needed | B-10 |
| B-15 | P2 | AI grading/mock interviews with transparent rubrics and privacy controls | B-11 |
| B-16 | P2 | Offline sync / Backend auth strategy for possible cloud exposure | B-10 + ADR |

## 4. API handoff contract with Frontend

**Before FE integration:** publish versioned `openapi.json`, change notes and response/error examples. Never claim an endpoint is ready until implemented and tested. FE pins the schema snapshot in its repository and generates `openapi.ts` from it.

Changes to API:

1. Update Pydantic model, use case and tests.
2. Export and compare OpenAPI.
3. Identify compatibility impact; breaking changes require coordinated migration or `/api/v2`.
4. Document FE action: update pinned snapshot → regenerate types → run tests.

**Proposed MVP endpoints** (exact shapes come only from the current OpenAPI): `GET /tracks`, `GET /topics`, `GET /topics/{slug}`, `GET /questions`, `GET /questions/{id}`, `GET /reviews/due`, `POST /reviews/grade`, `GET /statistics/overview`, all under `/api/v1`; `GET /healthz` is outside this prefix.

## 5. Reference commands (execute only after scripts exist)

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

Run `uv run alembic upgrade head` only against an explicitly verified local/test DB. **Never** migrate user data without checking the URL. These are target quality gates, not claims of existing commands or passing tests.

## 6. Definition of Done for every B-xx task

- [ ] All acceptance criteria met; no unintended edits to another repository.
- [ ] Tests cover positive and failure cases for changed behavior.
- [ ] Relevant content/schema/DB/API documentation updated if contracts change.
- [ ] Actual tests/errors reported; Git diff and migrations reviewed.
- [ ] Nontrivial decisions are explained briefly in project docs or ADRs so the learning project remains understandable.

**Agent report format:** `Task ID / changed files / resulting behavior / DB impact / OpenAPI impact / checks actually run / unrun or blocked checks / required FE follow-up`.

## 7. First AI agent instruction

> Implement **B-01 — Bootstrap and local infrastructure** only, using `AGENTS.md` and this Implementation Plan. Inspect the repository structure and `git status` first. Do not create content entities, FSRS logic, or PostgreSQL models ahead of schedule, beyond minimal local database setup necessary for health/development. Run available checks and report their real results. Do not edit Frontend or automatically begin B-02.
