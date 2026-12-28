# Local MVP review and integration handoff

B-10 prepares the backend for acceptance; **release is still blocked** on human
content approval and frontend adoption of the real contract. Start with the
[release notes](release-notes.md) and [B-05 card inventory](b05-content-review.md).
There are 33 prepared cards, all `review`, and no approved/published cards.
An empty question catalog is therefore expected, even with a healthy API.

## Review the cards

Open the Markdown files from the B-05 inventory in your editor. Review Quick and
Standard answers, code and expected output, runtime caveats, sources, difficulty,
and usefulness for a short recall session. The inventory includes seven static
10–15-minute selections. Examples remain display-only; the backend never runs them.
Source-check dates are not human approval. Record uncertain facts as corrections
or questions before deciding to publish.

Record each decision in `docs/b05-content-review.md` or the reviewed content change:

| Question ID | Reviewed content revision | Decision | Human reviewer | Date | Corrections / source check |
| --- | --- | --- | --- | --- | --- |
| Fill in the stable ID | Exact revision reviewed | approved / changes requested | Reviewer | YYYY-MM-DD | Evidence or required edits |

No entry above is an approval. Substantive corrections increment
`content_revision` and need approval of that new revision. Moving a file or changing
only status does not increment it. Keep IDs stable; use a new ID for a different
conceptual question. [Content format](content-format.md) defines identity and aliases.

After explicit human approval, change only approved files to `published` and
ensure their prerequisites and `question:<id>` links resolve to published cards.
An approved card with an unapproved dependency must wait or receive a separately
reviewed correction; do not auto-publish its dependency. Release needs 30–50
approved cards. Update the corpus's pending-review assertions in
`tests/unit/test_content_examples.py` and
`tests/integration/db/test_release_http.py` alongside the approval record; these
currently protect the intentionally unpublished catalog.

Run content lint/index and relevant tests, restart FastAPI to rebuild its snapshot,
then close B-05's publication checkbox only when its actual criteria hold. Do not
use test fixtures as a publication path. If you provide more technical documents,
select the material explicitly, propose drafts and review them using this same
process. New documents do not automatically authorize quizzes, imports or P1 work.
Private originals/transcripts stay outside Git; do not paste private text into logs.

## Run the services independently

Follow [README first run](../README.md#first-run) for pinned dependencies, private
`.env` setup and the verified local migration target. PostgreSQL runs in the
backend's Compose project and FastAPI runs on the host:

```bash
docker compose up -d --wait postgres
# Run only after verifying DATABASE_URL selects the intended local database.
uv run --frozen alembic -x database=interview_hub upgrade head
uv run --frozen python -m app
```

Backend defaults to `127.0.0.1:8000`; PostgreSQL is published only on `127.0.0.1`.
`/healthz` is liveness, not proof of a migrated database. The first due/statistics
requests verify the persistence path. Back up existing learning history before
operational changes; [backup/restore](../README.md#basic-backup-and-restore) does
not reset or overwrite the working database.

The independent frontend must first adopt
[OpenAPI v0.4.0](openapi/v0.4.0.json), regenerate types and reconcile consumers as
described in [the B-10 compatibility handoff](openapi-policy.md#b-10-integration-checkpoint).
Its existing `0.0.0-mock-f07.1` snapshot is incompatible. This is a separate frontend
task, not permission to edit its sources from the backend repository.

After that handoff, in the frontend's own checkout follow its lockfile/README and
set `API_INTERNAL_URL=http://127.0.0.1:8000` and
`NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`. Its inspected `pnpm dev` script
binds Next.js to `127.0.0.1`; use port 3000, matching the backend CORS allowlist.
For production builds the browser API URL must also be set at build time. Never
use a mock API process for real acceptance or share dependencies/source directories.
Inspect listeners before acceptance; there should be no public API, database or
admin listener, no wildcard CORS, and no public tunnel.

## Acceptance checklist after both blockers are resolved

Use a deliberately selected local acceptance database, distinct from everyday
learning history. Apply migrations only after checking that target. Use approved
canonical content. Keep browser devtools available to inspect the actual API
requests and distinguish UI errors from service failures.

- Compare both pinned artifacts and live `/openapi.json` with backend v0.4.0.
- Open topics, filter and paginate questions, open a card, and verify its answer
  is hidden until reveal. Check supported depths, code display and source links.
  Reveal alone must not add a review event.
- Grade once. Check the persisted `reviewEventId` and `nextDueAt`, one added
  attempt, one rating count, and coverage of one distinct published ID.
- Simulate a lost grade response/cancel. Retry the **same full body and UUID**;
  only one event may exist. Cancellation does not guarantee database rollback.
  Another payload with that UUID must produce 409. Do not manufacture a new UUID
  to escape an uncertain outcome. Full-page unresolved-intent recovery must be
  assessed in the frontend; no durable outbox is promised in MVP.
- Refresh and restart the API. Confirm statistics and the original grade replay
  survive. Before `nextDueAt`, that card is not due; at/after the stored instant,
  confirm it appears in the queue and can be reviewed again. Keep new cards in the
  catalog rather than inventing overdue entries.
- Verify empty queue/history, safe unknown question/topic 404, recoverable network
  errors, correct CORS, keyboard reveal/grade and a narrow mobile layout.

Record backend/frontend revisions, both artifact versions, approved IDs/revisions,
database migration, date and observed outcomes. Only then close the remaining
B-10 checklist and the PRD's two-service Definition of Done. Current backend HTTP
tests are technical evidence, not a browser session or human editorial acceptance.

## Reproduce the backend rehearsal

Use [the isolated PostgreSQL instructions](../README.md#isolated-postgresql-tests).
With the dedicated test server running:

```bash
TEST_DATABASE_ADMIN_URL=postgresql+asyncpg://interview_test:test_only_password@127.0.0.1:55436/interview_hub_test uv run --frozen pytest tests/integration/db/test_release_http.py -q
```

Tests create/drop UUID-named databases, start/stop loopback FastAPI subprocesses,
and use temporary published copies. They never migrate the development database,
publish canonical content, fetch external sources or execute examples. Socket
access is required. Existing B-07/B-08 tests separately cover rollback, scheduler
fixtures and deterministic due-time boundaries without waiting for wall-clock time.
