# B-10 MVP readiness — 2026-12-27

**Status: backend rehearsal prepared; MVP release blocked.** This is a readiness
record, not a declaration that the two-service product has shipped.

| Item | Current value |
| --- | --- |
| HTTP API / pinned artifact | `/api/v1`, OpenAPI **0.4.0**, `docs/openapi/v0.4.0.json` |
| Python package version | 0.1.0; independent of API and content revisions |
| Scheduler | Py-FSRS **6.3.4**, fixed settings, fuzzing disabled, card serialization v1 |
| Database migration | `0001_learning_state`; no B-10 migration |
| Prepared source-checked cards | **33**: 10 Event Loop, 23 Promises/async-await |
| Human-approved / published cards | **0 / 0**; all 33 remain `review` |
| Observed frontend artifact | **0.0.0-mock-f07.1**, explicitly mock-only and incompatible |

The backend provides bounded catalog reads, atomic/idempotent recall grading,
persisted due dates and factual statistics. B-10 adds live HTTP tests with isolated
PostgreSQL, actual FastAPI process restart, lost-response/cancel retry and concurrent
first/existing-card submissions. It also provides
[editorial and acceptance instructions](onboarding.md) and the
[concrete frontend handoff](openapi-policy.md#b-10-integration-checkpoint).
No runtime API, schema, scheduler, dependency or content changes are introduced.

## Release blockers and remaining acceptance

1. The user will review cards after this preparation block. Record human-approved
   IDs/revisions, publish 30–50 with valid references and rerun validation before
   closing B-05/B-10's publication gate. Source checks and synthetic publication
   in tests are not approval.
2. The frontend still consumes its provisional mock contract. It must independently
   pin v0.4.0, regenerate types and adapt catalog, grade confirmation, due pagination
   and statistics. Adding mock-only fields to the backend is outside B-10.
3. Run the browser workflow against both real services and approved content,
   including reveal, retries, empty/404 states, due time, refresh and restart.
   The frontend was inspected read-only; it was not started, modified or tested.
   Backend rehearsal does not close frontend F-08 real-integration acceptance.

## MVP limitations and follow-up

Local single-user mode has no production authentication. The supported API launcher
and PostgreSQL Compose mapping bind loopback; public deployment is out of scope.
Content changes require an API restart. The ordinary question catalog is empty
until approval/publication. New cards are not due until a first grade schedules them.
Ratings measure recall; statistics are all-time attempts, rating counts, current
coverage and due count. No topic/period report, mastery score or quiz correctness
is implied. Cancelling an HTTP request cannot promise cancellation of a committed
grade; retain its UUID and full body for retry.

Next steps are editorial corrections/approval, the separate frontend contract
handoff, and real two-service acceptance. Record final checked revisions and results
before declaring MVP ready. Further uploaded technical documents can inform
reviewed drafts under the existing content format. B-11 quizzes, import tooling,
Sprint, search expansion and all P2 features remain unstarted and require their
own task after MVP acceptance.

## Verification

Final local check results and their limits are recorded in the
[B-10 Implementation Plan entry](implementation-plan.md#b-10--mvp-integration-and-release-readiness).
Remote CI and actual browser integration are separate unverified gates.
