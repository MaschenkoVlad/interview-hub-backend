# ADR-BE-003 — PostgreSQL learning-state foundation

Status: accepted for B-06, 2026-12-26.

## Context and scope

Git remains the canonical catalog. B-06 introduces storage primitives for learning
state; B-07 owns Py-FSRS, profile-row locking, retry semantics and the GradeReview
use case/API. No scheduler is called and no review endpoint is introduced here.

## Decision

Use SQLAlchemy **2.0.48** with its asyncio extra, asyncpg **0.31.0** and Alembic
**1.18.4**, pinned in `pyproject.toml` and `uv.lock`. Each transaction owns a new
`AsyncSession`. A unit of work commits on successful context exit and rolls back
on errors/cancellation; repositories never commit. Domain ports and dataclasses
contain no ORM/framework objects. The composition root owns/disposes a lazy
engine; catalog/health requests need no connection or migration.

`0001_learning_state` creates five tables:

- `study_profiles`: UUID, display name, timezone and creation timestamp. Seed
  exactly one profile, ID `00000000-0000-0000-0000-000000000001`, name `Local profile`,
  timezone `UTC`. `ON CONFLICT (id) DO NOTHING` and repeated `upgrade head` preserve
  settings and creation time. There is no implicit startup/request seeding.
- `review_states`: composite PK `(profile_id, question_id)`, JSONB card and scheduler
  parameters, `scheduler_version`, positive `serialization_version`, `due_at`,
  nullable `last_reviewed_at`, `updated_at` and positive row `version`.
- `review_events`: UUID PK, unique `(profile_id, request_id)`, question ID,
  `again/hard/good/easy`, reviewed timestamp, positive content revision and
  before/after JSONB snapshots. The first before-state is SQL NULL. A PostgreSQL
  statement trigger rejects UPDATE, DELETE and TRUNCATE, including direct SQL.
  There are no cascading deletes. Administrative DDL can still remove tables;
  this is an append-only application invariant, not a security boundary against
  a database owner.
- `study_sessions`: UUID, profile, `kind='review'`, start and nullable finish;
  finish cannot precede start. Storage only, with no session workflow or API.
- `study_session_items`: PK `(session_id, position)`, nonnegative zero-based
  position, question ID, nullable review event UUID, unique `(session_id, question_id)`.

The optional `profile_settings` table is deferred: timezone already lives on the
profile and B-06 has no preference-editing use case. This does not block B-06.

All timestamps use PostgreSQL `timestamptz`. Connections set timezone UTC;
the adapter rejects naive datetime writes and normalizes aware writes/reads to
UTC. Profile timezone is a presentation preference. Content IDs are bounded
strings with no SQL content table or content foreign key; historical IDs remain
valid even when the current Git catalog no longer publishes them.

The B-06 plan explicitly says **foreign keys only to profiles**. Accordingly,
state/event/session profile IDs have non-cascading FKs; session-item UUIDs remain
logical references. There is deliberately no stronger inferred FK to sessions
or events. Any future session write use case must validate existence, matching
question and profile ownership transactionally; this schema alone does not
guarantee those relations. Adding those FKs later requires a new migration and
an explicit change to the plan's restriction.

Indexes are `(profile_id, due_at)` and `(profile_id, reviewed_at DESC)`. Row
`version` is stored without inventing an optimistic-lock policy. `save_state`
is an upsert primitive that requires callers to serialize writers; it is **not**
GradeReview. The planned B-07 profile lock must precede reads/writes, including
the first card. Unique-key/concurrent-conflict and transaction rollback tests
here do not claim B-07 grading idempotency or lost-update acceptance.

## Serialization

The opaque `fsrs_card` JSON is supplied by the future pinned scheduler adapter.
No Py-FSRS package is installed in B-06; tests use explicitly labeled synthetic
storage fixtures, not purported library serialization fixtures.

Event snapshots use a separate strict envelope:

```text
snapshot_version: 1
fsrs_card: JSON object
scheduler_version: nonblank string
serialization_version: positive integer (card codec version)
scheduler_parameters: JSON object
due_at: offset-bearing UTC timestamp
last_reviewed_at: offset-bearing UTC timestamp or null
```

Both before and after snapshots retain their own versions/settings. The original
next due timestamp can be read even after current state changes. Unsupported or
missing envelope versions fail decoding; no silent interpretation or history
rewriting. B-07 must pin and validate the actual library card/parameter format.

## Operations and validation

Alembic is the sole schema/seed mechanism; no `create_all()` startup path.
The CLI requires `-x database=<name>` matching validated `DATABASE_URL`, a loopback
host and no query routing overrides. Apply only after inspecting the local
target; never automatically migrate an unfamiliar database. Downgrade removes
learning data and requires explicit operator authorization outside disposable tests.

Tests use `TEST_DATABASE_ADMIN_URL` only, require the separate
`interview_hub_test` admin database, and create/drop UUID-named databases per test.
They never fall back to `.env`/`DATABASE_URL`. `compose.test.yaml` runs PostgreSQL
17.9 on `127.0.0.1:55436`, with tmpfs and no development volumes. CI supplies this
test server and runs the marked suite explicitly. See [README](../../README.md).

## References

- [SQLAlchemy asyncio sessions and engine lifecycle](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [Alembic asyncio and connection sharing](https://alembic.sqlalchemy.org/en/latest/cookbook.html#using-asyncio-with-alembic)
- [SQLAlchemy 2.0.48](https://pypi.org/project/SQLAlchemy/2.0.48/),
  [Alembic 1.18.4](https://pypi.org/project/alembic/1.18.4/),
  [asyncpg 0.31.0](https://pypi.org/project/asyncpg/0.31.0/)
