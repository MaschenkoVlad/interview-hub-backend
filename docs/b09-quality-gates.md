# B-09 quality verification — 2026-12-27

Scope: backend security, tests, CI, operational documentation and nonbinding
catalog measurements. No content publication, frontend changes or B-10 E2E work.
The canonical catalog still contains **33 review cards and 0 published cards**.

## Security and architecture matrix

| Boundary | Evidence |
| --- | --- |
| Domain/application depend on inner layers and stdlib only | `tests/unit/test_architecture.py`; existing fake-port catalog, grading, due and statistics unit tests |
| Only loopback API launch; unsafe configuration fails before startup | `tests/unit/test_config.py`, `test_startup.py`; staged launcher smoke |
| Exact configured CORS origins, no credentials, restricted methods/headers | `tests/contract/test_cors.py`, `test_reviews.py`, `test_security.py` |
| Simple cross-origin POST cannot grade without JSON Content-Type | `test_security.py` checks absent, text, form and multipart content types; application never called |
| Correlated status/duration logs exclude body, credentials, raw paths and query text | `tests/contract/test_errors.py`, `test_reviews.py`, `test_security.py` |
| Validation errors omit arbitrary extra-field names as well as values | `test_security.py` query/body regressions failed before the fix, then passed; unknown names become `<extra>` |
| URL IDs never select files; unpublished cards remain hidden | `tests/contract/test_security.py`, `test_catalog.py`; `tests/integration/test_content_repository.py` |
| HTML/MDX, unsafe links, YAML constructors and executable directives rejected | `tests/unit/test_content_parser.py`, `test_content_schemas.py` |
| Published display-only Python/JS and HTTP source links remain inert | `tests/integration/test_content_security.py`: startup and HTTP with socket/process calls blocked, execution sentinel untouched |
| SQL migrations, immutable history, atomic grading, lock contention and retries | 63 PostgreSQL tests in `tests/integration/db`, each with its own disposable database |
| HTTP fields, error envelope and historical schemas remain compatible | `tests/contract/test_openapi.py` and `scripts/export_openapi.py --check` |

CORS is a browser access policy, not authentication. The supported launcher
remains local-only and disables proxy-header trust. There is no public-deployment
mode or new authentication bypass. Browser grading sends `application/json`;
pinned FastAPI's strict Content-Type behavior is now explicitly regression-tested.

The only runtime behavior correction is redaction of extra-field names in 422
details. Known field locations stay useful. No routes, schema fields, dependency
pins, migrations, scheduler policy or canonical content changed. OpenAPI remains
the byte-identical **v0.4.0** artifact. The [API policy](openapi-policy.md) records
the behavior and consumer impact; no new type generation is required for B-09.

## Reproducible gates and results

Commands and test-server setup are in [README](../README.md#checks).

- `uv sync --frozen` and `uv lock --check --offline`: passed with uv 0.9.26.
- Ruff lint/format and `mypy app`: passed.
- Content lint/index: passed, 33 valid review cards, zero published.
- Pytest: **570 non-PostgreSQL + 63 PostgreSQL = 633 passed**, no skipped cases
  across the two complementary runs. This includes 18 new B-09 regressions.
- OpenAPI export check and historical semantic comparisons: passed.
- `scripts/build_smoke.py`: passed staged compilation, `python -m app` launch,
  health and bounded catalog requests, and live schema comparison over local TCP.
- `scripts/benchmark_catalog.py --samples 100`: completed all three sizes below.

Existing `.venv/bin` tools and the local pinned uv installation were used.
Initial unknown-field regression failures and Ruff formatting issues were fixed.
Sandbox restrictions initially blocked uv cache access, Docker, local binding
and PostgreSQL TCP. Approved reruns passed; these were environment failures,
not skipped validation. No private archives or external LLMs were used; normal
builds/tests did not fetch source URLs or execute snippets.

CI now orders locked installation → Ruff/format → mypy → content lint/index →
non-DB/isolated PostgreSQL tests → OpenAPI drift → staged runtime smoke. Docker
cleanup is unconditional. The staged smoke tests the existing host-Python
deployment; no Docker API image or packaging system was added. Remote GitHub
Actions was not executed in this session.

## Backup/restore drill

Using PostgreSQL 17.9 tools from the test Compose service, a separate one-off
drill created two UUID-named databases on the isolated server at loopback port
55436. It migrated one, changed its profile timezone, graded a synthetic card
with real Py-FSRS, dumped custom format, and restored into the other empty DB.
Checks passed for:

- Exact serialized FSRS state and event, including UUID and snapshot metadata.
- Preserved profile settings, Alembic revision and zero metadata drift.
- Replay of the original request UUID returning the original response with one event.
- The restored PostgreSQL trigger rejecting event modification.

Both databases were closed and removed afterward. This drill used synthetic
data only and never connected to the development database. It is an actual
local verification, not an additional automated CI test. README documents the
backup/restore procedure and separate retention of matching Git content/history.

## Catalog benchmark

The checked-in [raw result](benchmarks/b09-catalog.json) was produced by:

```bash
uv run --frozen python scripts/benchmark_catalog.py --samples 100
```

Environment: CPython 3.13.2, Darwin arm64, existing pinned dependencies. Each
temporary fixture has five topics and five concepts, about 1.46 KB Markdown per
card, including frontmatter, Quick/Standard text and a display-only code fence.
Fixture generation is excluded from timings. Startup includes the lifespan's
content scan/validation/index and adapter construction, with no DB connection.

Warm HTTP uses in-process TestClient, one warmup per route followed by 100
sequential requests. p95 is the nearest-rank observation; all responses must be
200 and the full catalog total is verified. File reads are blocked after startup.

| Cards | Startup ms | Topics p95 ms | Questions page (20) p95 ms | Detail p95 ms |
| ---: | ---: | ---: | ---: | ---: |
| 50 | 81.177 | 0.532 | 0.684 | 0.405 |
| 500 | 525.994 | 0.472 | 0.499 | 0.417 |
| 2000 | 1744.371 | 0.408 | 1.993 | 0.691 |

These are observations from one local run with synthetic data, not a latency
SLA, statistical guarantee or frontend measurement. They exclude TCP, database
reads, rendering and concurrent load. OS scheduling and warm caches affect the
results; the JSON also records p50 and maximum observations. Timing thresholds
are intentionally not CI gates. No performance-driven architecture change was
needed for B-09.

## Remaining boundaries

No known B-09 technical failures or incomplete subtasks remain. Actual frontend
snapshot adoption and two-service E2E were not verified. Human editorial approval
and publication remain open in B-02/B-05, deferred to B-10. That stage has not
started; no release-readiness or real-catalog acceptance is claimed.
