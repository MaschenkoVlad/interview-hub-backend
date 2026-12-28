# Interview Hub Backend

Independent Python/FastAPI backend for a curated technical catalog and persisted
review progress. **Implemented: B-01, B-02 content schemas, B-03 parser/index and
B-04 read-only catalog API/OpenAPI; B-05 content prepared for human review**.
The 33 JavaScript cards await human editorial approval in `review`, so the
public question index is currently empty. `/healthz` and the five `/api/v1`
catalog endpoints are available. B-06 adds PostgreSQL storage and migrations;
**B-07 implements atomic recall grading with Py-FSRS** at
`POST /api/v1/reviews/grade`. **B-08 adds the due queue and factual statistics**
at `GET /api/v1/reviews/due` and `GET /api/v1/statistics/overview`.
**B-09 adds security regression checks, a staged runtime build smoke and catalog
benchmarks**; see the [quality gates and measured results](docs/b09-quality-gates.md).
**B-10 prepares backend release verification** with real HTTP/PostgreSQL tests,
[review and acceptance instructions](docs/onboarding.md), and
[release notes](docs/release-notes.md). MVP release remains blocked on human
publication approval and the frontend's adoption of OpenAPI v0.4.0.
See [content format](docs/content-format.md) and the
[B-05 card inventory, source checks and editorial gate](docs/b05-content-review.md).

## Prerequisites and version policy

- CPython **3.13.x**. `.python-version` and `requires-python` restrict this project
  to the tested minor version; use a maintained patch release within that series.
- **uv 0.9.26**, enforced by `pyproject.toml` and used in CI. Install this version
  using the [official uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/),
  for example on macOS/Linux:

  ```bash
  curl -LsSf https://astral.sh/uv/0.9.26/install.sh | sh
  ```

- Docker Engine / Docker Desktop with Compose v2 or newer, for local PostgreSQL.

Direct dependencies are exact pins, with transitive versions and hashes in
`uv.lock`. Update versions deliberately and rerun checks; do not use unbounded
upgrades. B-06 pins SQLAlchemy 2.0.48, Alembic 1.18.4 and asyncpg 0.31.0.
B-07 pins Py-FSRS (`fsrs`) **6.3.4**, without optimizer extras.

## First run

Run from this repository root. No frontend checkout or process is needed.

```bash
uv sync --frozen
cp .env.example .env
```

Edit `.env` and replace `POSTGRES_PASSWORD` with a local password. Use URL-safe
characters (letters, digits, `_`, `-`) because the value is interpolated into
`DATABASE_URL`. Keep `.env` private. If port 5432 is occupied, change
`POSTGRES_PORT`; both Compose and `DATABASE_URL` use that value.

```bash
docker compose up -d --wait postgres
uv run --frozen alembic -x database=interview_hub upgrade head
uv run --frozen python -m app
```

In another terminal:

```bash
curl -i http://127.0.0.1:8000/healthz
```

Expect HTTP 200, `{"status":"ok"}`, and an `X-Request-ID` response header.
Interactive docs are at `http://127.0.0.1:8000/docs`; live OpenAPI is at
`http://127.0.0.1:8000/openapi.json`. See [catalog API policy](docs/openapi-policy.md).

Before the migration command, verify privately that `.env` / `DATABASE_URL`
selects this checkout's intended local database and port. Environment variables
override `.env`. `-x database=interview_hub` must match that selected name;
substitute your explicitly chosen local database if different. Do not migrate
an unfamiliar database. See the migration section below.

The API runs on the host; Compose manages only PostgreSQL, pinned to
`postgres:17.9-bookworm`. No backend Dockerfile is necessary at this stage.
The database port is bound explicitly to **127.0.0.1**, with data in the
project's named `postgres_data` volume. Changing a password in `.env` does not
change the credentials of an already initialized database.

To stop without deleting data:

```bash
docker compose stop postgres
```

`/healthz` reports HTTP-process liveness only. It performs no database calls,
so the catalog API and its tests also work with PostgreSQL stopped. Without
`.env`, the API uses local defaults and a credential-free placeholder database
URL. The engine is lazy; catalog/health routes perform no DB operations. Grading,
due and statistics require the explicitly migrated local database. Migrations
and the local-profile seed run explicitly, never during server startup.

## Configuration

Environment variables override `.env`. Settings are validated before the server
starts; invalid values stop startup with exit code 2 and a safe
`configuration_invalid` log, without printing the submitted configuration.

| Variable | Default / format |
| --- | --- |
| `APP_ENV` | `development`; also accepts `test` |
| `API_HOST` | `127.0.0.1`; also accepts `::1` (loopback only) |
| `API_PORT` | `8000`; integer 1–65535 |
| `LOG_LEVEL` | `INFO`; `DEBUG`, `WARNING`, `ERROR`, `CRITICAL` also accepted |
| `CONTENT_DIR` | This checkout's `content/` directory by default, independent of working directory; explicit relative paths resolve from the process working directory |
| `CORS_ALLOWED_ORIGINS` | Comma-separated exact origins, initially `http://localhost:3000,http://127.0.0.1:3000`; empty disables CORS access |
| `DATABASE_URL` | PostgreSQL URL with `postgresql+asyncpg` scheme and database name; used by the lazy DB adapter and explicitly selected Alembic migrations |
| `POSTGRES_PASSWORD` | Required by Compose; set in `.env` |
| `POSTGRES_PORT` | Compose host port, default `5432`; binding remains loopback |

CORS origins cannot contain wildcards, credentials, paths, queries, or fragments.
GET and POST are enabled for browser requests; credentials are disabled.
The local service has no authentication and is not configured for public deployment.

Application logs are JSON with UTC timestamps, request ID, method, route template,
status, duration, and error code. They omit request/response bodies, raw URLs,
configuration values, and exception text. Uvicorn's raw access log is disabled.
A valid UUID `X-Request-ID` is preserved; missing, invalid or duplicate values are
replaced. This header is a transport correlation ID, separate from the grade body's
`requestId` idempotency key.

## Checks

```bash
uv sync --frozen
uv lock --check
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app
uv run --frozen python scripts/lint_content.py
uv run --frozen python scripts/build_content_index.py
uv run --frozen python scripts/export_openapi.py --check
uv run --frozen pytest
uv run --frozen python scripts/build_smoke.py
docker compose --env-file .env.example config --quiet
```

Tests isolate environment settings and `.env` files and never connect to a
development database. Without `TEST_DATABASE_ADMIN_URL`, PostgreSQL cases are
reported as **skipped**, not passed; run the full database suite below.
Coverage includes health, startup failure, CORS,
correlation IDs, safe 404/405/422/500 responses, logging, pinned catalog OpenAPI
and bootstrap compatibility, catalog filters/pagination/DTOs, content schemas,
production parsing, reference/cycle validation,
immutable indexes, aliases, filesystem safety, CLI failures and startup caching.
Content integration tests use temporary trees, never edit canonical cards, and
never connect to a database. Tests do not execute snippets or request source URLs.
GitHub Actions installs from the lockfile, checks Ruff/format/mypy and content,
runs the non-DB suite and isolated PostgreSQL suite, checks OpenAPI drift, then
compiles and launches a staged backend. No external source URLs are fetched.
The build smoke copies only `app/` and `content/` to a temporary directory, starts
the supported `python -m app` launcher on an ephemeral loopback port, and checks
health, bounded catalog reads and the live OpenAPI. It uses isolated settings,
an unused DB address and no `.env`, and stops its own process afterward.
Local sandbox execution needs permission to bind/connect to loopback sockets.

Optional, nonbinding performance measurements (not a CI timing threshold):

```bash
uv run --frozen python scripts/benchmark_catalog.py --samples 100
```

This creates disposable synthetic 50/500/2000-card catalogs, measures startup and
warm in-process HTTP p50/p95/max, and checks that warm reads do not read files.
It does not publish canonical cards, call a DB, run snippets or fetch URLs.
The result is not frontend/TCP performance or a release acceptance claim.

## Database foundation and migrations (B-06)

The initial migration creates `study_profiles`, `review_states`, `review_events`,
`study_sessions`, and `study_session_items`. Only learning state is stored here;
there is no SQL question/content table. The seed creates one stable local profile
with UTC timezone. Repeating `upgrade head` preserves that profile and settings.
The optional `profile_settings` table is deferred. Schema decisions and the
session-reference limitation are recorded in [ADR-BE-003](docs/adr/003-progress-persistence.md).

With `DATABASE_URL` privately verified against your intended **local** database:

```bash
uv run --frozen alembic -x database=interview_hub current
uv run --frozen alembic -x database=interview_hub upgrade head
uv run --frozen alembic -x database=interview_hub check
```

The name must match `DATABASE_URL`, with a loopback host and no query options.
Commands do not use a default target silently. Migrations never run at startup;
do not use `create_all()`, reset volumes or edit an applied revision. A downgrade
deletes learning data: require an explicit operator decision and backup before
using it outside the disposable test databases.

Async repositories return domain values and share a transaction-owned session.
State and event writes commit together on successful context exit; failures
roll back. Timestamps reject naive Python datetimes and persist as `timestamptz`,
normalized to UTC. Events retain versioned before/after snapshots with scheduler
settings, and PostgreSQL rejects their UPDATE/DELETE/TRUNCATE. The storage upsert
requires serialized callers; B-07's GradeReview provides the profile lock/retry
algorithm described below.

## Isolated PostgreSQL tests

Run only the dedicated test Compose file; it has fixed test credentials, tmpfs
storage, no development volumes and the loopback port `55436`:

```bash
docker compose -f compose.test.yaml --env-file /dev/null up -d --wait postgres
TEST_DATABASE_ADMIN_URL=postgresql+asyncpg://interview_test:test_only_password@127.0.0.1:55436/interview_hub_test uv run --frozen pytest
docker compose -f compose.test.yaml --env-file /dev/null down
```

Use `pytest -m postgres` for only SQL tests or `pytest -m 'not postgres'` for the
offline suite. Tests require the admin database name `interview_hub_test` on
loopback and a role with `CREATEDB`; they create a fresh UUID-named database per
case, apply Alembic and drop only that database after closing connections.
They never read `DATABASE_URL` as a test fallback and never reset development
data. Invalid configured test targets fail instead of being skipped.

SQL coverage includes clean/repeated upgrades, seed preservation, metadata drift,
disposable downgrade/re-upgrade, UTC/naive dates, keys/FKs/checks, immutable events,
JSONB version/settings round trips, rollback and concurrent duplicate-key failure.
B-07 adds real Py-FSRS grading/restart, profile-lock contention, concurrent first
reviews and independent updates, duplicate/conflicting UUIDs, and injected rollback
before/after event insertion and at COMMIT. Fixed native scheduler fixtures cover
all ratings, learning/relearning, serialization, UTC and boundary timestamps.

## Basic backup and restore

Back up both dynamic PostgreSQL state and the matching Git content/history.
The dump does not contain Markdown. Record the backend commit, Alembic revision,
OpenAPI version and scheduler pin with each backup; keep local uncommitted
content separately if necessary. Dumps contain private learning history and
profile data: `backups/` and `*.dump` are ignored by Git, and a second private
copy should live outside this checkout. Never include `.env` in Git backups.

First verify that this checkout's Compose service and `interview_hub` are the
intended local database. The following uses the PostgreSQL **17** client inside
the existing service, avoiding a mismatched host client. Choose a fresh filename;
stop if dumping or archive validation fails. Commands require a running service.

```bash
umask 077
mkdir -p backups
backup_file="backups/progress-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T postgres pg_dump -U interview --dbname=interview_hub \
  --format=custom --no-owner --no-privileges > "$backup_file" && \
docker compose exec -T postgres pg_restore --list < "$backup_file" > /dev/null
```

`pg_dump` takes a consistent snapshot while the API runs. Archive listing checks
that it is readable; a **restore drill** verifies its contents. Restore only your
trusted dump into a **new empty database**, leaving the working database intact.
Do not run Alembic first: the archive already includes schema, seed and migration
revision. `createdb` must succeed before `pg_restore` runs; choose another new name
if that database already exists. There is no `--clean` or overwrite step here.

```bash
restore_database="interview_hub_restore_$(date -u +%Y%m%dT%H%M%SZ)"
docker compose exec -T postgres createdb -U interview --template=template0 "$restore_database" && \
docker compose exec -T postgres pg_restore -U interview --dbname="$restore_database" \
  --single-transaction --exit-on-error --no-owner --no-privileges < "$backup_file"
```

After successful restore, privately point `DATABASE_URL` at **that restored local
database** with the correct credentials and port, using the matching backend
revision. Verify before starting the API:

```bash
uv run --frozen alembic -x database="$restore_database" current
uv run --frozen alembic -x database="$restore_database" check
```

Inspect the profile, counts, due dates and an existing `requestId` replay against
the restored copy; compare with the snapshot time, not later live activity.
Switch the working configuration only after verification. Keep the original
database and dump until recovery is accepted; deletion is an explicit operator
decision. Roles/passwords are not restored by this single-database dump: these
commands use the existing local role. Back up Git history through a private
remote or Git bundle; repository backup/commits are separate operator actions.

PostgreSQL documents the snapshot behavior in
[pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) and the restore
options in [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html).
The B-09 disposable restore drill and its limits are recorded in the
[quality report](docs/b09-quality-gates.md).

## Atomic recall grading (B-07)

After applying the B-06 migration, a **published** question or direct alias can be
graded through `POST /api/v1/reviews/grade` with
`{questionId, rating, requestId}`. Rating is `again`, `hard`, `good` or `easy`.
Generate a UUID once per intended grade and keep the same complete body on retry.
The response is `{questionId, rating, reviewedAt, nextDueAt, reviewEventId}` with
UTC timestamps. See [request/response examples](docs/openapi-policy.md).

`GradeReview` locks the local profile inside a READ COMMITTED transaction, checks
the UUID, invokes Py-FSRS once for a new grade, and commits state/event together.
Identical canonical question/rating retries return the persisted original result;
different payloads with that UUID return 409. Unknown/unpublished IDs are 404,
invalid bodies 422, and a missing seed 503. Other failures return safe 500s and
keep the UUID retry-safe. Existing FSRS state is never silently reset on a codec
or policy mismatch. The detailed policy is [ADR-BE-004](docs/adr/004-fsrs-transactional-grading.md).

There is no B-07 schema migration, startup seeding or content publication.
The actual 33 cards remain `review`; testing uses isolated published copies.
Session workflows and scheduler settings remain outside this stage.

## Due queue and statistics (B-08)

`GET /api/v1/reviews/due?offset=0&limit=20` returns
`{items: [{question: QuestionSummary, dueAt}], total, offset, limit}`. Only stored
states for currently published IDs with `dueAt <= now` qualify, sorted by due
time then ID. Pagination matches the catalog bounds (maximum 100). New cards
remain in the catalog and do not become overdue before a grade.

`GET /api/v1/statistics/overview` returns all-time `totalAttempts`, four integer
`ratingDistribution` counts, `coverage: {reviewedQuestions, publishedQuestions,
ratio}` and `dueCount`. Coverage counts distinct reviewed IDs still published;
the ratio is in `[0,1]`, or null for an empty catalog. Archived/missing/alias-source
history remains in attempts/ratings without transferring progress to replacements.
Ratings measure recall, not quiz correctness or readiness.

Both endpoints are read-only and use the current in-memory content index plus
PostgreSQL projections. Profile timezone does not change the UTC due cutoff.
Missing seed returns 503; failed reads return safe 500s. State/history survive
restart; content publication changes take effect after rebuilding the startup
index. No migration or content publication is introduced by B-08.

Tests cover exact/microsecond time boundaries, midnight/DST, empty histories,
retired IDs, changing publication counts, stable pagination, actual grade/retry,
app restart and constant SQL query count. See the
[API contract and frontend handoff](docs/openapi-policy.md).

## Catalog API (B-04)

`GET /api/v1/tracks`, `/topics`, `/topics/{slug}`, `/questions` and
`/questions/{id}` read the startup snapshot through application use cases.
All lists use `{items, total, offset, limit}`, default limit 20, maximum 100 and
stable ascending ID order. Questions filter by `topic` ID, `difficulty` and
`priority`; topics filter by `track` ID and published-question `priority`.
Question detail returns inert Markdown in `answer` and source metadata in
`sourceLinks`. Aliases return the canonical published card; unavailable IDs are 404.

```bash
curl -i 'http://127.0.0.1:8000/api/v1/topics?track=senior-frontend'
curl -i 'http://127.0.0.1:8000/api/v1/questions?offset=0&limit=20'
uv run --frozen python scripts/export_openapi.py
```

The 33 canonical cards remain `review`: question lists are empty and their
detail requests return 404 until human publication approval. Tests exercise
published responses using temporary copies only, including the complete B-05
corpus and pagination across it. The content includes 10 Event Loop questions
and 23 Promises/async-await questions, each estimated at 2–3 minutes.

Frontend handoff: pin [OpenAPI v0.4.0](docs/openapi/v0.4.0.json) and regenerate
types in the independent frontend repository. Exact fields, errors, examples,
compatibility review and the standalone TypeScript compile check are documented
in [the API policy](docs/openapi-policy.md).

## Content build (B-03)

The same offline pipeline powers both scripts and the FastAPI startup lifespan:
scan → strict YAML → Markdown sections → Pydantic → references/cycles → read-only
index. All statuses are validated; only `published` cards enter `by_id`,
`by_topic` and `by_track`. Direct aliases resolve archived IDs to published cards.
Restart the server to pick up content changes; requests do not scan files.

`lint_content.py` prints a validation/count summary. `build_content_index.py`
builds the full in-memory snapshot and prints a deterministic JSON manifest of
IDs, groups, aliases and counts. The manifest is diagnostic output, not an HTTP
contract or a second content store. Neither command writes files. Both exit 1
on invalid content and report the first error using a content-relative filename
and error code, without printing card text. Supply `--content-dir /path/to/content`
to validate an explicitly selected local tree; otherwise scripts always use this
checkout's `content/`, independent of `.env` and the current working directory.

Missing files, unsafe YAML/Markdown, unresolved references, cycles and symlinks
fail the build and prevent server startup. Startup logs use `content_invalid`
without source text, content paths or traceback details; run the linter against
the same directory for diagnostics. Empty valid catalogs are allowed.

PyYAML **6.0.3** now runs at the file boundary; Markdown tokenization uses
`markdown-it-py` **4.0.0**. HTML/MDX and executable directives are rejected;
examples remain inert text. No external links are fetched during builds or reads.

## Architecture and scope

`app/composition.py` wires FastAPI, middleware and routes. `app/core` owns
configuration/logging; `app/api` owns HTTP DTOs and errors.
`app/domain/content` owns immutable entities and the `ContentRepository` port.
`app/infrastructure/content` owns file schemas, parsing, validation, indexes and
`FileContentRepository`. The composition root builds one snapshot per startup.
File schemas remain separate from domain entities and HTTP DTOs.
`app/application/content/catalog.py` orchestrates catalog reads through the domain
port; `/api/v1` routes validate parameters and map explicit camelCase DTOs.

See [AGENTS.md](AGENTS.md), [architecture](docs/architecture.md),
[PRD](docs/prd.md), and [implementation plan](docs/implementation-plan.md).
Git-managed content will remain canonical; PostgreSQL will store dynamic learning
state. The frontend remains an independent repository.

Hello World!