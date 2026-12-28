# B-05 content review record — 2026-12-26

**Prepared:** 33 Russian-language cards, 10 Event Loop and 23 Promises/async-await.
Thirty cards are new; the original three keep their IDs, bodies, revisions and
2026-12-21 metadata. Six concepts extend the existing two topics; both role
tracks continue to reference the same canonical cards. No aliases or retired IDs
are needed because no existing question was replaced or removed.

**Publication pending:** all 33 files are `review`. Explanations and examples
were AI-authored and source-checked, not approved by a human. The public question
catalog therefore remains empty. B-05 is not fully accepted until human editorial
review and publication; B-02's original editorial gate remains open too.

**Scheduling decision (2026-12-26):** human review/publication is deferred to
the final B-10 stage, before real-catalog E2E acceptance and release. B-06 through
B-09 development can proceed using isolated published test fixtures. Canonical
cards remain `review`; this deferral does not approve any card or start B-06.

The source checks below were performed on 2026-12-26 by reading MDN, WHATWG HTML
and Node.js documentation. Expected output was reviewed by reasoning from those
rules. No JavaScript was executed, no runtime benchmark or browser compatibility
matrix was run, and no private conversations were imported. Sources are references,
not copied manuals. `previously_difficult` remains false (the schema default):
there is no supplied historical evidence to set it true.

## Card inventory and factual check scope

Each link opens the actual reviewable card. Every card has Quick and Standard
answers, a display-only code example, source links, runtime scope, difficulty,
priority and a 2–3-minute estimate. New cards have `last_verified_at: 2026-12-26`;
the original cards' renewed source check is recorded here without rewriting them.
The source column identifies the documentation used for the stated check; full
canonical URLs also remain in each card's frontmatter.

| Card | Distinct learning objective checked | Sources |
| --- | --- | --- |
| [js-event-loop-001](../content/questions/javascript/event-loop/js-event-loop-001.md) | Ready Promise reaction before timer; pending Promise caveat | [MDN: Using microtasks in JavaScript](https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide); [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) |
| [js-event-loop-002](../content/questions/javascript/event-loop/js-event-loop-002.md) | Run-to-completion in one agent; no preemption by a queued job | [MDN: JavaScript execution model](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model) |
| [js-event-loop-003](../content/questions/javascript/event-loop/js-event-loop-003.md) | Nested microtasks append to the queue; starvation | [MDN: Using microtasks in JavaScript](https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide) |
| [js-event-loop-004](../content/questions/javascript/event-loop/js-event-loop-004.md) | Thrown microtask error versus rejected reaction Promise | [MDN: Using microtasks in JavaScript](https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide); [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then) |
| [js-event-loop-005](../content/questions/javascript/event-loop/js-event-loop-005.md) | Timer threshold, nesting clamp and no exact deadline | [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) |
| [js-event-loop-006](../content/questions/javascript/event-loop/js-event-loop-006.md) | Multiple task sources; no universal timer/message FIFO | [WHATWG HTML: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops) |
| [js-event-loop-007](../content/questions/javascript/event-loop/js-event-loop-007.md) | rAF runs before repaint, is one-shot, and has no fixed interval | [MDN: requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) |
| [js-event-loop-008](../content/questions/javascript/event-loop/js-event-loop-008.md) | Ready await does not guarantee a visible intermediate DOM state | [WHATWG HTML: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops); [MDN: await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await) |
| [js-event-loop-009](../content/questions/javascript/event-loop/js-event-loop-009.md) | Node check/poll context; I/O callback versus top-level timers | [Node.js: The event loop](https://nodejs.org/en/learn/asynchronous-work/event-loop-timers-and-nexttick) |
| [js-event-loop-010](../content/questions/javascript/event-loop/js-event-loop-010.md) | Top-level Node CommonJS versus ESM nextTick ordering | [Node.js: queueMicrotask versus process.nextTick](https://nodejs.org/api/process.html#when-to-use-queuemicrotask-vs-processnexttick) |
| [js-promises-001](../content/questions/javascript/promises/js-promises-001.md) | Synchronous executor versus deferred reaction | [MDN: Promise() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise); [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then) |
| [js-promises-002](../content/questions/javascript/promises/js-promises-002.md) | Fulfilled await still suspends the current async function | [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function); [MDN: await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await) |
| [js-promises-003](../content/questions/javascript/promises/js-promises-003.md) | Resolved can remain pending while adopting another result | [MDN: Promise() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise); [MDN: Promise.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve) |
| [js-promises-004](../content/questions/javascript/promises/js-promises-004.md) | First resolve/reject wins without stopping the executor | [MDN: Promise() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise) |
| [js-promises-005](../content/questions/javascript/promises/js-promises-005.md) | Return value, throw and adoption determine the derived Promise | [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then); [MDN: Promise.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve) |
| [js-promises-006](../content/questions/javascript/promises/js-promises-006.md) | Missing return detaches completion and failure from the chain | [MDN: Using promises](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises) |
| [js-promises-007](../content/questions/javascript/promises/js-promises-007.md) | Independent branches versus transformed chain values | [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then) |
| [js-promises-008](../content/questions/javascript/promises/js-promises-008.md) | Sibling onRejected cannot catch onFulfilled errors | [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then); [MDN: Promise.prototype.catch()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/catch) |
| [js-promises-009](../content/questions/javascript/promises/js-promises-009.md) | Catch fallback recovers; rethrow preserves rejection | [MDN: Promise.prototype.catch()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/catch) |
| [js-promises-010](../content/questions/javascript/promises/js-promises-010.md) | Finally transparency, awaited cleanup and replacement failure | [MDN: Promise.prototype.finally()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/finally) |
| [js-promises-011](../content/questions/javascript/promises/js-promises-011.md) | Thenable assimilation; asynchronous call versus property access | [MDN: Promise.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve); [MDN: Promise() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise) |
| [js-promises-012](../content/questions/javascript/promises/js-promises-012.md) | All preserves input order, fails fast, and does not cancel | [MDN: Promise.all()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all) |
| [js-promises-013](../content/questions/javascript/promises/js-promises-013.md) | AllSettled reports each outcome in input order | [MDN: Promise.allSettled()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/allSettled) |
| [js-promises-014](../content/questions/javascript/promises/js-promises-014.md) | Any seeks success; AggregateError and empty input | [MDN: Promise.any()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/any) |
| [js-promises-015](../content/questions/javascript/promises/js-promises-015.md) | Race selects an outcome; empty input and no cancellation | [MDN: Promise.race()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/race) |
| [js-promises-016](../content/questions/javascript/promises/js-promises-016.md) | Async wrapper adopts a result but returns a different reference | [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function); [MDN: Promise.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve) |
| [js-promises-017](../content/questions/javascript/promises/js-promises-017.md) | Return await exposes rejection to the local catch | [MDN: await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await); [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function) |
| [js-promises-018](../content/questions/javascript/promises/js-promises-018.md) | Async executor return is ignored; detached errors/pending outer Promise | [MDN: Promise() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise); [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function) |
| [js-promises-019](../content/questions/javascript/promises/js-promises-019.md) | ForEach discards callback Promises; await undefined is not a join | [MDN: Array.prototype.forEach()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/forEach) |
| [js-promises-020](../content/questions/javascript/promises/js-promises-020.md) | Start independent operations before awaiting; no CPU parallelism claim | [MDN: Promise.all()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all); [MDN: Using promises](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises) |
| [js-promises-021](../content/questions/javascript/promises/js-promises-021.md) | Fetch HTTP status versus rejection; body decoding is another step | [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch) |
| [js-promises-022](../content/questions/javascript/promises/js-promises-022.md) | Cooperative AbortSignal cancellation; no server rollback guarantee | [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort); [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch) |
| [js-promises-023](../content/questions/javascript/promises/js-promises-023.md) | Rejection handling belongs to each derived branch | [MDN: Promise.prototype.then()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then); [MDN: Window unhandledrejection event](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event) |

## Technical spot checks and duplicate review

The following are **agent checks**, not human acceptance. An editor still needs
to review the explanations, expected output and usefulness of the complete set.

- `js-event-loop-003`: the nested microtask goes after the already queued reaction,
  giving first → second → nested → timer; recursive filling can prevent progress.
- `js-event-loop-005`: the HTML algorithm clamps delay below 4 ms when its
  nesting level exceeds 5. This is not a universal rule for the sixth timer
  registered anywhere in a program, and is not a Node.js timing claim.
- `js-event-loop-006/007/008`: no fixed ordering between different task sources,
  no fixed 16 ms rAF interval, and no claim that a ready await forces paint.
- `js-event-loop-009/010`: examples explicitly identify Node.js, file format and
  evaluation context. I/O-phase immediate ordering is distinguished from top-level
  timing; nextTick priority is not asserted for callbacks already inside microtasks.
- `js-promises-003/004`: adopting a pending Promise fixes the external resolution
  without fulfilling it; a later reject cannot override that choice.
- `js-promises-008/009/010`: handler errors propagate to the derived Promise;
  fallback catch recovers; successful finally preserves the prior result but
  failed cleanup replaces it.
- `js-promises-012–015`: input order is distinguished from completion order;
  empty all/allSettled fulfill, empty any rejects, empty race stays pending.
  None of these combinators cancels underlying operations.
- `js-promises-017/018/019`: local catch needs await to observe a returned
  Promise's rejection; async executor return is ignored; the forEach example
  uses a pending gate so accidental ready-microtask ordering cannot hide the bug.
- `js-promises-021/022/023`: HTTP failure is separate from transport rejection;
  abort requires API support and does not undo server effects; handling the
  source Promise does not handle an independent derived branch.

The inventory was reviewed for overlapping learning objectives. Intentional
related pairs remain separate: executor timing (001) versus repeated resolution
(004); value transformation (005) versus a lost return (006); branch values (007)
versus branch errors (023); suspension (002) versus rendering (event-loop-008);
combinator selection (012–015) versus operation start time (020) and cancellation
(022). Numeric IDs in this paragraph without a prefix are Promises IDs.

No merge, deletion or invented historical-difficulty flag was required. Automated
checks reject duplicate IDs/slugs/references and compare normalized titles,
Quick answers and Standard answers for exact copies. They do not claim semantic
deduplication; the distinct-objective inventory records that editorial reasoning.

## Static selections for short review

These are suggested file selections, not a new session endpoint, planner or
persisted study feature. Minutes are sums of `estimated_minutes`, not measured
completion times; use fewer cards when discussion takes longer. Dependencies
are learning references, so these selections can be used for review after the
foundations have been studied.

| Selection | Cards | Estimated minutes |
| --- | --- | --- |
| Promise lifecycle | js-promises-001, 003, 004, 011, 016 | 13 |
| Chaining and recovery | js-promises-005, 006, 007, 008, 009 | 14 |
| Error boundaries | js-promises-010, 017, 018, 023 | 12 |
| Combinators | js-promises-012, 013, 014, 015 | 12 |
| Async coordination and I/O | js-promises-002, 019, 020, 021, 022 | 15 |
| Browser queue fundamentals | js-event-loop-001, 002, 003, 004, 005 | 13 |
| Rendering and runtime contrasts | js-event-loop-006, 007, 008, 009, 010 | 15 |

Within each row abbreviated numeric IDs use that row's prefix. The seven
selections cover all 33 cards once, totaling 94 estimated minutes.

## Human publication gate

`AGENTS.md` requires: “Never commit unreviewed AI-generated content directly as
`published`.” The content lifecycle additionally requires human editorial approval.
An implementation request is not evidence that someone has reviewed these new
answers. No approval or reviewer identity has been fabricated.

Before publishing, a human needs to review the linked files and record the
approved IDs, revisions, reviewer and date in the content change or this record.
Corrections to substantive answers increment `content_revision`; status-only
changes do not. Publish only the approved subset whose prerequisites and question
links are also published, then rerun content lint/index and the relevant tests.
The current review-status corpus assertion must be updated alongside that recorded
approval. Unapproved cards remain hidden. The publication subtask in the
Implementation Plan deliberately stays unchecked.

## Validation and impact

The production parser/linter validates all 33 cards offline. Corpus tests check
answers, code presence, metadata, references and exact text duplicates. Existing
parser/HTTP scenarios use the original three-card subset. A new integration test
publishes all 33 only in a temporary copy, validates stricter published references,
and reads every detail plus both pages through the actual FastAPI application.
No test fetches source links or executes snippets.

Local validation: Ruff lint/format, `mypy app`, content lint/index, OpenAPI drift
check, and **429 pytest tests** passed. Formatting findings were corrected before
the final Ruff checks. Checks use existing `.venv/bin` tools; dependencies and
`uv.lock` are unchanged, so no dependency installation was needed. Database checks,
JavaScript execution, remote CI and a new TypeScript generation run were not
performed; B-05 changes no DB or wire contract.

OpenAPI stays at **v0.2.0**, with no semantic diff or new endpoints. No migration,
production Python change, frontend regeneration or frontend repository edit is
required. Taxonomy gains content entries using existing DTOs. The remaining
blocker is human editorial approval/publication, not a technical test failure.
B-06 has not started.
