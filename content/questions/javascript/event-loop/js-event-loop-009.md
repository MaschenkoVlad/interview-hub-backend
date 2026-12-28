---
id: js-event-loop-009
slug: node-immediate-versus-timeout
title: Всегда ли setImmediate в Node.js выполняется раньше setTimeout(fn, 0)?
topic_id: javascript-event-loop
concept_id: js-node-scheduling
difficulty: senior
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites: []
technology_version: Node.js 20+ / libuv 1.45+; standalone CommonJS file; not browser code
last_verified_at: 2026-12-26
source_references:
- title: 'Node.js: The event loop'
  url: https://nodejs.org/en/learn/asynchronous-work/event-loop-timers-and-nexttick
---

## Quick Answer

Нет: на верхнем уровне CommonJS-файла универсального порядка этой пары нет.
Если оба поставлены внутри I/O callback, например `fs.readFile`, `setImmediate`
выполнится раньше этого нового таймера. Контекст постановки существенен.

## Standard Answer

`setImmediate` обрабатывается в фазе check после poll; таймер зависит от
достижения порога задержки и прохода event loop. Начиная с libuv 1.45
(Node.js 20) таймеры в итерации обрабатываются после poll; старые схемы фаз
нельзя переносить без оговорок.

Пример предназначен для отдельного `.cjs` файла, где доступен `__filename`.
Он фиксирует I/O-контекст, а не делает вывод о любых двух callbacks программы.

## Code Examples

```javascript
const { readFile } = require("node:fs");
readFile(__filename, () => {
  setTimeout(() => console.log("timer"), 0);
  setImmediate(() => console.log("immediate"));
});
// immediate → timer
```
