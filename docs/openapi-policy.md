# API contract — B-04 catalog / B-07 grading / B-08 due and statistics

Backend owns this contract. The frontend handoff is **OpenAPI v0.4.0**, pinned at
[docs/openapi/v0.4.0.json](openapi/v0.4.0.json), with `info.version = "0.4.0"`
and OpenAPI 3.1.0. Copy this exact artifact into the independent frontend
repository and regenerate TypeScript types there; do not generate against an
unversioned live development server. No frontend files are changed by the backend.
The Python project package remains 0.1.0; HTTP schema version is maintained in
`app/core/version.py` and is independent of package/content revisions.

## Implemented routes and shapes

| Method / path | operationId | HTTP 200 schema |
| --- | --- | --- |
| `GET /healthz` | `getHealth` | `HealthResponse`: `{"status":"ok"}` |
| `GET /api/v1/tracks` | `listTracks` | `TrackPage` |
| `GET /api/v1/topics` | `listTopics` | `TopicPage` |
| `GET /api/v1/topics/{slug}` | `getTopic` | `TopicDetailResponse` |
| `GET /api/v1/questions` | `listQuestions` | `QuestionPage` |
| `GET /api/v1/questions/{id}` | `getQuestion` | `QuestionResponse` |
| `POST /api/v1/reviews/grade` | `gradeReview` | `GradeReviewResponse` |
| `GET /api/v1/reviews/due` | `listDueReviews` | `DueReviewPage` |
| `GET /api/v1/statistics/overview` | `getStatisticsOverview` | `StatisticsOverviewResponse` |

All catalog lists have `{items, total, offset, limit}`. `total` counts all matching
items **before** pagination. Empty results and offsets at/past the end return
HTTP 200 with `items: []`, keeping the matching total and requested bounds.
No cursor, next-page URL, or inferred learning state is returned.

| Parameter | Applies to | Semantics |
| --- | --- | --- |
| `offset` | All three lists | Integer ≥0, default 0 |
| `limit` | All three lists | Integer 1–100 inclusive, default 20; values outside the bounds return 422 |
| `track` | Topics | Exact track **ID**, not slug; unknown valid ID gives an empty page |
| `priority` | Topics | Topics containing at least one **published** question with this priority |
| `topic` | Questions | Exact topic **ID**, not slug; unknown valid ID gives an empty page |
| `difficulty` | Questions | `junior`, `middle`, `senior` |
| `priority` | Questions | `core`, `important`, `optional` |

All filters intersect before slicing. Items sort by immutable ID ascending,
independent of file path/title. Every list is bounded, including taxonomy lists.
Unknown query keys are rejected with 422. Scalar parameters should appear once;
repeated scalar query keys use their last value. Empty/invalid identifiers and
enum values return 422. IDs/slugs are at most 128 characters, matching
`^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$`. Parameters never select filesystem paths.

Topic priority is derived from question priority; taxonomy has no priority field.
It is unrelated to a track's numeric topic weight. Without a priority filter,
topics/tracks remain visible even when they have no published questions.

| DTO | Fields |
| --- | --- |
| `TrackResponse` | `id`, `slug`, `title`, nullable `description`, `topics: [{topicId, weight}]` |
| `TopicResponse` | `id`, `slug`, `title`, nullable `description` |
| `ConceptResponse` | Topic fields plus `topicId`, `prerequisites` (concept IDs) |
| `TopicDetailResponse` | Topic fields plus `concepts` sorted by ID, restricted to this topic |
| `QuestionSummary` | `id`, `slug`, `title`, `topicId`, `conceptId`, `difficulty`, `priority`, `estimatedMinutes`, `contentRevision` |
| `QuestionResponse` | Summary fields plus `answer`, `tags`, `prerequisites` (canonical question IDs), `sourceLinks`, `technologyVersion`, `lastVerifiedAt`, `previouslyDifficult` |

Question detail returns `answer: {quick, standard, deepDive, codeExamples,
seniorNotes, pitfalls}`. `quick` and `standard` are required strings; all six keys
are present, with null for absent optional sections. Text is the original
LF-normalized Markdown, including display-only fenced code. It is not HTML or
executable code. Lists contain summaries and no answer bodies. There is no quiz
`answerKey`, filesystem path, raw frontmatter or publication status in any DTO.

`sourceLinks` is `[{title, url}]`, mapped from file `source_references`.
`technologyVersion` and `lastVerifiedAt` are required nullable fields.
`lastVerifiedAt` is the editorial **date** `YYYY-MM-DD`, not a timestamp or evidence
of human publication approval. Review datetimes include the UTC offset, serialized
as `Z`; logs use `+00:00`. UUIDs such as `requestId` are JSON strings.

Only published cards are listed or fetched. Unknown, draft, review and unaliased
archived IDs produce the same 404. A direct archived-ID alias returns HTTP 200
with the canonical published card and its canonical `id`; it does not redirect
or add duplicate list entries. Frontend should retain that returned ID.

Answer reveal remains frontend state. Markdown reference definitions may span
sections: preserve full-card context when rendering sections. Handle same-card
anchors and `question:<id>` links as defined in [content-format.md](content-format.md).
Do not enable raw HTML, MDX, embedded resources or executable snippets.

## Examples

Local requests (the API binds to loopback):

```bash
curl -i 'http://127.0.0.1:8000/api/v1/tracks?offset=0&limit=20'
curl -i 'http://127.0.0.1:8000/api/v1/topics?track=senior-frontend'
curl -i 'http://127.0.0.1:8000/api/v1/topics/javascript-promises'
curl -i 'http://127.0.0.1:8000/api/v1/questions?topic=javascript-promises&difficulty=middle&priority=core&offset=0&limit=20'
```

The B-05 corpus contains 33 `review` cards awaiting human editorial approval,
so its question list is:

```json
{"items": [], "total": 0, "offset": 0, "limit": 20}
```

The following is an illustrative published detail shape, not publication of a card:

```json
{
  "id": "js-example-001",
  "slug": "example-question",
  "title": "Example question?",
  "topicId": "javascript-promises",
  "conceptId": "js-promise-execution",
  "difficulty": "middle",
  "priority": "core",
  "estimatedMinutes": 3,
  "contentRevision": 1,
  "answer": {
    "quick": "Short Markdown explanation.\n",
    "standard": "Standard Markdown explanation.\n",
    "deepDive": null,
    "codeExamples": null,
    "seniorNotes": null,
    "pitfalls": null
  },
  "tags": [],
  "prerequisites": [],
  "sourceLinks": [],
  "technologyVersion": null,
  "lastVerifiedAt": null,
  "previouslyDifficult": false
}
```

## Recall grading (B-07 / Gate G3)

`POST /api/v1/reviews/grade` accepts exactly these required camelCase fields;
unknown keys, snake_case names, invalid IDs/UUIDs and other rating values are 422:

```json
{
  "questionId": "js-promises-001",
  "rating": "good",
  "requestId": "f0a1d3c5-3d2c-421d-8af0-4b318d793de6"
}
```

`rating` is `again | hard | good | easy`, a recall self-rating, not quiz correctness.
`questionId` uses the catalog ID constraints and resolves direct aliases to a
published canonical card. Unavailable cards return 404 before any database work.
The migration-seeded local profile is selected server-side; there is no `profileId`
or client timestamp field. The actual corpus remains unpublished pending B-10's
editorial gate, so these examples require a separately approved published card.

Both a new grade and an identical retry return HTTP 200. Example with the fixed
B-07 clock and pinned scheduler policy:

```json
{
  "questionId": "js-promises-001",
  "rating": "good",
  "reviewedAt": "2026-12-27T12:00:00Z",
  "nextDueAt": "2026-12-27T12:10:00Z",
  "reviewEventId": "89a8c0b2-e16e-49d4-a9d7-222999f0996d"
}
```

All five fields are required/non-null (`GradeReviewResponse`); UUIDs/timestamps
are strings. `reviewedAt` is server time acquired under the profile lock;
`nextDueAt` is the persisted FSRS result, never a frontend calculation. No card
parameters, internal state or content bodies are returned.

Generate one UUID per intentional grade and retain the complete body for retry.
The key is `(local profile, requestId)`; canonical question ID + rating identifies
the payload. The same alias/canonical ID and rating replay **the original five
fields**, even after later grades/revisions, without recomputing FSRS. Reusing
the UUID for a different canonical question or rating returns 409. Distinct UUIDs
are separate grades and are serialized, including concurrent first reviews.
Network/500 failures can be retried with the same UUID. A missing seed returns
503 and requires the documented local migration setup; the API never seeds it.

Current publication is checked before replay. A now-unavailable unaliased question
returns 404. Aliases do not merge historical states or rewrite events; changing
the canonical identity can make reuse of an old event UUID conflict. See
[ADR-BE-004](adr/004-fsrs-transactional-grading.md) for this boundary and rollback policy.
`X-Request-ID` may change on every attempt; it is not the body idempotency key.

## Due queue and statistics (B-08)

Both reads select the migration-seeded local profile server-side and perform no
writes, state initialization, scheduler calculation or content-file parsing.
Missing profile is 503; database failure is a safe 500, never fake empty data.
Only the current startup content index is used; restart to pick up publication
changes. The profile timezone does not move due instants or create a calendar-day
cutoff. Each request samples server time once and compares UTC instants.

`GET /api/v1/reviews/due?offset=0&limit=20` returns stored review states with
`due_at <= now` whose **exact question ID is currently published**. It uses the
catalog bounds (`offset >= 0`, default `limit=20`, maximum 100); unknown query
keys are 422. Sorting is ascending `(dueAt, question.id)`, with visibility applied
before pagination. `total` counts all matching states before pagination, including
when an offset is past the end. Items and total share one database statement
snapshot. Separate requests are live views: grades/time changes can move rows
between pages; refresh from offset 0 after grading.

Each item is `{question: QuestionSummary, dueAt: timestamp}`. The summary reuses
the exact catalog DTO (no answers, private content or FSRS internals); use its
`id` to retrieve the question detail. `dueAt` is the persisted timestamp in UTC
with `Z`. A published card without a stored state is **new**, not overdue:
discover it through `/questions`. Before any grades, the response is:

```json
{"items": [], "total": 0, "offset": 0, "limit": 20}
```

For example, after grading `js-promises-001`, a later due response has an item
whose `question` is that card's catalog summary and whose `dueAt` equals the
persisted `nextDueAt` from grading. No date is recomputed on reads.

`GET /api/v1/statistics/overview` accepts no query parameters (unknown keys are
422) and returns required fields:

| Field | Meaning |
| --- | --- |
| `totalAttempts` | All saved local-profile review events, across all dates and content revisions; identical grade retries add none |
| `ratingDistribution` | Integer counts `{again, hard, good, easy}` across those events; all four keys are present and sum to `totalAttempts` |
| `coverage.reviewedQuestions` | Count of distinct event `questionId` values intersecting the current published ID set |
| `coverage.publishedQuestions` | Current published catalog size; each canonical ID counted once |
| `coverage.ratio` | `reviewedQuestions / publishedQuestions`, a fraction in `[0,1]`; `null` when no cards are published, otherwise 0 for no reviews |
| `dueCount` | Same exact-ID visibility and inclusive time condition as the due queue, without pagination |

Example after one `good` event for one of three published cards, at its due time:

```json
{
  "totalAttempts": 1,
  "ratingDistribution": {"again": 0, "hard": 0, "good": 1, "easy": 0},
  "coverage": {"reviewedQuestions": 1, "publishedQuestions": 3, "ratio": 0.3333333333333333},
  "dueCount": 1
}
```

A fresh migrated database with the actual unpublished corpus returns zero
attempts, all zero ratings, zero coverage counts, `ratio: null` and `dueCount: 0`.
These are recall facts, not quiz correctness, mastery or interview readiness.
There are no interval/topic filters, trends or derived readiness scores in B-08.
All DB aggregates within one overview share a statement snapshot; separate due
and overview requests can differ if a grade commits or a due instant passes.

Moves/revisions with the same ID preserve coverage. New publication changes its
denominator. Archived, draft, review and missing IDs leave the queue and coverage,
but their events remain in all-time attempts/ratings. Historical alias-source
events/states are **not transferred to the target**: an old overdue state must
not masquerade as the target's current schedule. Grading an alias now persists
the canonical target ID and therefore counts normally. No history is rewritten,
no states are merged and coverage cannot exceed 100%. This applies
[ADR-BE-005](adr/005-content-identity.md), without a progress migration.

## Errors, correlation and CORS

Every response includes `X-Request-ID`. One valid incoming UUID is normalized
and preserved; absent/invalid/duplicate header values get a new UUID. This is
transport correlation, not a review idempotency key. Error DTOs use:

```json
{
  "error": {"code": "not_found", "message": "Not Found", "details": null},
  "requestId": "d08c8729-99d9-48b2-8c55-4534805d13b4"
}
```

| Status | Code | Behavior |
| --- | --- | --- |
| 404 | `not_found` | Unknown topic slug or unavailable question ID; `details: null` |
| 405 | `method_not_allowed` | Unsupported method; preserves `Allow: GET` |
| 409 | `review_request_conflict` | Grade UUID reused for another canonical question or rating; null details |
| 422 | `validation_error` | `message: "Request validation failed"`; `details: [{location, type}]`, no submitted values |
| 500 | `internal_error` | Generic message, null details; no exception text or stack trace |
| 503 | `profile_unavailable` | Local profile seed missing; null details |

For `?limit=0`, details are
`[{"location":["query","limit"],"type":"greater_than_equal"}]`. Validation type
codes follow pinned Pydantic. OpenAPI declares `ErrorResponse` for 422, not
FastAPI's default `HTTPValidationError`.

B-09 fixes a privacy leak in validation locations: an unknown body/query key is
user-supplied data too. For `extra_forbidden`, its name is now replaced with
`<extra>`, for example `{"location":["body","<extra>"],"type":"extra_forbidden"}`.
Declared field locations (such as `limit` or `requestId`) stay unchanged. Error
codes, statuses and DTO shapes are unchanged; **v0.4.0 remains byte-identical**
and needs no new frontend type generation. Consumers should display the generic
unknown-field error without depending on echoed arbitrary property names.

Allowed origins default to exactly `http://localhost:3000` and
`http://127.0.0.1:3000`; configuration replaces that list. CORS allows GET and POST,
Content-Type and X-Request-ID, exposes X-Request-ID, and disables credentials.
Allowed origins receive CORS headers on errors too. Preflights use Starlette's
standard 200/400 text responses with a correlation header, not the JSON envelope.

## Export, compatibility review and frontend handoff

```bash
uv run --frozen python scripts/export_openapi.py
uv run --frozen python scripts/export_openapi.py --check
```

Export sorts JSON keys and includes a final newline. It is independent of CWD,
`.env`, configuration environment, content, DB and server startup. Optional
`--output PATH` supports an isolated review artifact. `--check` exits 1 for a
missing/different artifact, prints a deterministic unified diff, and never
rewrites it. CI runs the check plus contract tests.

Semantic review against [v0.3.0](openapi/v0.3.0.json): **additive**. Two GET paths
and five schemas are new: `DueReviewResponse`, `DueReviewPage`,
`RatingDistributionResponse`, `CoverageResponse`, `StatisticsOverviewResponse`.
Every previous path, operationId and schema remains identical; regression tests
compare v0.1.0, v0.2.0 and v0.3.0. Historical artifacts are unchanged. No removals,
renames, database migration, content-format or CORS changes are required.

Consumer handoff: update the pinned snapshot to **v0.4.0.json**, regenerate types,
and use `listDueReviews` and `getStatisticsOverview` with the named DTOs above.
Handle empty queues, nullable coverage and 503/500 read failures; multiply a
non-null ratio by 100 only for percentage display. Retain the existing grading
UUID/retry behavior. Catalog/grading behavior is unchanged. Frontend adoption is
a separate repository action; the backend does not edit or contact its owner
automatically.

Generated TypeScript can be checked without the frontend or adding Node
dependencies to this Python project. Install pinned tools into a temporary
directory, then generate and compile the checked-in compile-only consumer:

```bash
contract_tmp=$(mktemp -d)
npm install --prefix "$contract_tmp" --ignore-scripts --no-audit --no-fund --save-exact openapi-typescript@7.6.1 typescript@5.7.3
"$contract_tmp/node_modules/.bin/openapi-typescript" docs/openapi/v0.4.0.json --output "$contract_tmp/schema.ts"
cp tests/contract/typescript/catalog.ts "$contract_tmp/catalog.ts"
cp tests/contract/typescript/reviews.ts "$contract_tmp/reviews.ts"
cp tests/contract/typescript/study-queries.ts "$contract_tmp/study-queries.ts"
"$contract_tmp/node_modules/.bin/tsc" --strict --noEmit --target ES2022 --module NodeNext --moduleResolution NodeNext "$contract_tmp/catalog.ts" "$contract_tmp/reviews.ts" "$contract_tmp/study-queries.ts"
```

This separate tooling installation needs npm access. Ordinary Python tests,
content builds and OpenAPI drift checks make no external-link requests. Future
contract edits must update DTOs/routes, behavioral tests, artifact and this
handoff record. Breaking changes require `/api/v2` or an explicitly coordinated
compatibility window; published snapshots must not silently change meaning.

## B-10 integration checkpoint

Read-only inspection on 2026-12-27 found the adjacent frontend still pinning
`contracts/openapi.json` version **0.0.0-mock-f07.1**, with explicit mock-only
metadata. F-08's mock checks do not prove compatibility with backend **0.4.0**.
The backend artifact is unchanged; these are differences from a provisional
frontend fixture, not new breaking changes to a released backend API.

| Consumer area | Existing frontend assumption | Required v0.4.0 integration |
| --- | --- | --- |
| Tracks/topics lists | Bare arrays; `Track.topicIds` | Read bounded `{items,total,offset,limit}` pages; membership is `topics: [{topicId,weight}]`; traverse pages as needed |
| Question filter | `topicId` parameter; priority can be `advanced` | Send `topic`; only `core`, `important`, `optional` priorities; unknown keys/values are 422 |
| Question answer | Quick/Standard/optional Deep Dive | Support nullable `deepDive`, `codeExamples`, `seniorNotes`, `pitfalls` and supplied metadata; keep reveal local |
| Grade confirmation | Echoed body `requestId` required | Response contains `questionId`, `rating`, `reviewedAt`, `nextDueAt`, `reviewEventId`; retain the request UUID locally for retry, do not expect it echoed |
| Due queue | `{items}` contains the entire queue | Honor `total`, `offset`, `limit` and refresh pagination after grades |
| Statistics | `attempts`, flat coverage percent/counts, topics, reporting interval and profile timezone | Use all-time `totalAttempts`, rating counts, nested `coverage` and `dueCount`; show `ratio * 100` when non-null; remove unsupported period/topic/timezone assumptions |

The frontend follow-up must pin the exact backend artifact, regenerate types,
adapt consumers and runtime guards, update its fixtures/tests, and perform browser
acceptance against the real API. Type generation alone cannot fix behavioral
differences. Do not add backend fields, fake reports, a proxy or a compatibility
shim to preserve these mock-only assumptions. API v0.4.0 remains the authority.

B-10 backend HTTP tests compare the actual subprocess `/openapi.json` to the
artifact and exercise real CORS, grades, retries, conflicts, persistence and
concurrency. No frontend source or snapshot was modified. The two-service gate
remains open; [onboarding](onboarding.md) records its prerequisites and manual flow.
