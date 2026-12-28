---
id: js-promises-020
slug: start-independent-operations-before-await
title: Как ожидать две независимые операции без последовательного запуска?
topic_id: javascript-promises
concept_id: js-async-coordination
difficulty: middle
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-012
- js-promises-002
technology_version: ECMAScript 2017+; native async functions in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.all()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all
- title: 'MDN: Using promises'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises
---

## Quick Answer

Вызовите обе операции до ожидания их общего результата, например через
`await Promise.all([first(), second()])`. Последовательные `await first()`
и `await second()` запускают вторую только после успеха первой.
Конкурентное ожидание I/O не означает параллельного выполнения JavaScript на двух CPU.

## Standard Answer

`Promise.all` получает уже вычисленные аргументы: функции запускаются при
построении массива. Если передать сами функции без вызова, `all` их не вызовет.
В примере оба сообщения `start` появляются до `done`.

Такой запуск подходит независимым операциям. Для зависимости по данным нужен
последовательный шаг. При большом числе операций лимит конкурентности задают
отдельно: `all` не ограничивает количество запросов и не отменяет их при отказе.

## Code Examples

```javascript
async function task(name) {
  console.log("start", name);
  await Promise.resolve();
  return name;
}
async function run() {
  const values = await Promise.all([task("a"), task("b")]);
  console.log("done", values.join(","));
}
run();
// start a → start b → done a,b
```
