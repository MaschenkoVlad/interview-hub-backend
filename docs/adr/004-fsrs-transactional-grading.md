# ADR-BE-004 — Py-FSRS and transactional recall grading

Status: accepted for B-07, 2026-12-27.

## Decision and boundary

`GradeReview` orchestrates the content, persistence and `ReviewScheduler` domain
ports. HTTP only validates/maps DTOs. `PyFsrsScheduler` delegates scheduling to
**fsrs 6.3.4**, pinned in `pyproject.toml` and `uv.lock`; no optimizer or custom
FSRS formula is introduced. The existing B-06 tables/envelopes suffice, so there
is **no new migration or modification of an applied migration**.

## Scheduler policy and persisted format

Use pinned upstream defaults: 21 model weights, desired retention 0.9, learning
steps 60/600 seconds, relearning step 600 seconds, maximum interval 36500 days.
Disable interval fuzzing for reproducible scheduling. This is a fixed MVP policy,
not a settings endpoint. Record the complete native `Scheduler.to_json()` object
as `scheduler_parameters` with each state and event snapshot. Preserve the native
`Card.to_json()` object, `scheduler_version = "fsrs-6.3.4"` and
`serialization_version = 1`. The separate event envelope remains `snapshot_version = 1`.

Initialize a card only for an absent state, using an explicit review timestamp
and a UUID-derived integer card ID. That internal ID is not content identity and
is never exposed in the API; `(profile_id, question_id)` remains the storage key.
Restore with the library's native codec after validating the exact supported
version/settings, card fields, finite numeric bounds, state/step coherence and
agreement with envelope dates. Validate steps before native decoding, which can
otherwise default a missing step to zero. Invalid/incompatible data fails the
operation; never silently reset history or switch policy.

All calculations use aware UTC instants. The application samples its injectable
clock **after acquiring the profile lock and reading the current state**. Equal
instants and early reviews are allowed; backwards clocks are rejected without
writes. Profile timezone affects presentation only. Upgrades/settings changes
require a separate reviewed compatibility/migration policy and fixed-history
regression tests; synthetic B-06 test snapshots are not real FSRS cards.

## Transaction, concurrency and retry policy

1. Validate the HTTP body and resolve the requested ID/direct alias against the
   startup published catalog. Missing/draft/review/unaliased archived IDs are 404.
2. Open a fresh SQLAlchemy unit of work at explicit **READ COMMITTED** isolation.
   `SELECT ... FOR UPDATE` the seeded local `study_profiles` row before any
   progress lookup. A missing seed produces `503 profile_unavailable`; requests
   never create it. This profile lock covers every local grade, including different
   cards and the first review where no state row yet exists.
3. Under that lock read `(profile_id, request_id)`. Payload identity is the
   **resolved canonical question ID + rating**. Alias/canonical submissions with
   the same UUID and rating are identical retries; another canonical question or
   rating returns `409 review_request_conflict`. UUID spelling is normalized by
   parsing. Current content revision is not part of payload identity.
4. For a retry reconstruct all five response fields exclusively from the original
   immutable event. Do not read current state, sample time or invoke FSRS.
   Later reviews/content revisions do not change the response.
5. For a new UUID load the canonical state, call the scheduler once, save the
   next state (version starts at 1/increments) and append the event with current
   `content_revision`, before/after snapshots and the same reviewed timestamp.
6. Return success **only after context exit commits**. Scheduler, write, commit
   errors or cancellation roll back; the same UUID is safe to retry. An ambiguous
   connection failure after server commit is also retry-safe: the event is replayed
   if it committed, otherwise the grade is calculated on the retry.

READ COMMITTED ensures a waiting transaction sees its predecessor's committed
event/state after the lock is granted. The unique event key remains defense in
depth. State upsert is safe only under this serialization rule. Different UUIDs
are different intentional recall events, even with the same question/rating;
the client must keep its UUID when retrying. This tradeoff serializes the whole
single-user profile; a per-card policy requires another ADR.

Publication validation precedes replay: a now-unavailable unaliased question
returns 404 even if its UUID was previously stored. Aliases never rewrite old
events or merge existing states. A historical event for a now-retired canonical
ID conflicts if its UUID resolves to a different canonical ID after a merge;
history/state migration remains a separate explicit operation under ADR-BE-005.

## API, failures and validation

`POST /api/v1/reviews/grade`, operation `gradeReview`, accepts only camelCase
`{questionId, rating, requestId}` and returns HTTP 200 with
`{questionId, rating, reviewedAt, nextDueAt, reviewEventId}`, on both creation and
replay. Request UUID is independent of `X-Request-ID` transport correlation.
Errors retain the established envelope: 404, 409, 422, 503, or generic 500 for
unexpected storage/scheduler failures. Logs/DTOs omit card JSON and exceptions.
Exact configured origins may preflight POST with Content-Type/X-Request-ID;
credentials remain disabled. See [API policy](../openapi-policy.md).

Fixed native-output fixtures cover all ratings, learning/review/relearning,
Card/settings round trips and restart. Unit tests verify ordering, replay and
failures through fake ports. PostgreSQL tests use isolated UUID-named databases,
observe concurrent sessions waiting on the profile lock, verify serial state
chains, duplicate/conflicting UUIDs, and inject errors before/after event writes
and at COMMIT via a test-only deferred trigger. HTTP tests cover actual wiring,
rollback/retry, validation, CORS, correlation and safe error logging. Prior OpenAPI
paths/schemas remain unchanged in the additive **v0.3.0** artifact.

Due queue/statistics (B-08), publication, settings and session workflows are outside B-07.

## References

- [Py-FSRS 6.3.4 release and native API usage](https://pypi.org/project/fsrs/6.3.4/)
- [Fixed scheduler regression fixture](../../tests/fixtures/scheduler/fsrs-6.3.4.json)
- [PostgreSQL persistence foundation](003-progress-persistence.md)
- [Content identity policy](005-content-identity.md)
