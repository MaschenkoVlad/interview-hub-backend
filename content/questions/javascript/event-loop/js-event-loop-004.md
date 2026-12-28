---
id: js-event-loop-004
slug: microtask-error-versus-promise-rejection
title: Чем ошибка в queueMicrotask отличается от ошибки в Promise.then?
topic_id: javascript-event-loop
concept_id: js-task-queues
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites:
- js-promises-001
technology_version: Browser Window; native Promise and queueMicrotask; no Node.js ordering assumptions
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Using microtasks in JavaScript'
  url: https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide
- title: 'MDN: Promise.prototype.then()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
---

## Quick Answer

Оба способа откладывают callback в микрозадачу, но ошибки идут разными путями.
Исключение в `.then` отклоняет возвращённый Promise.
Исключение в `queueMicrotask` сообщается среде как обычная необработанная ошибка;
Promise для последующего `.catch` этот API не возвращает.

## Standard Answer

У `queueMicrotask` результат вызова — `undefined`. Если нужно локально обработать
ошибку его callback, `try/catch` должен находиться внутри callback: внешний
синхронный `try` к моменту ошибки уже закончится. У `.then` можно обработать
rejection через возвращённую цепочку.

В примере обе ошибки обработаны явно. Пример показывает два канала обработки,
а не рекомендует создавать ошибку для планирования работы.

## Code Examples

```javascript
queueMicrotask(() => {
  try {
    throw new Error("microtask");
  } catch (error) {
    console.log(error.message);
  }
});
Promise.resolve()
  .then(() => { throw new Error("reaction"); })
  .catch((error) => console.log(error.message));
// microtask → reaction
```
