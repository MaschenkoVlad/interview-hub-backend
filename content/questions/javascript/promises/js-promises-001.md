---
id: js-promises-001
slug: promise-executor-is-synchronous
title: "Что в new Promise выполняется синхронно, а что откладывается?"
topic_id: javascript-promises
concept_id: js-promise-execution
difficulty: junior
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags: [javascript, promises]
technology_version: "ECMAScript 2015+; native Promise in modern browsers"
last_verified_at: 2026-12-21
source_references:
  - title: "MDN: Promise() constructor"
    url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise
  - title: "MDN: Promise.prototype.then()"
    url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
---

## Quick Answer

Конструктор `new Promise(executor)` вызывает executor синхронно, до возврата
из конструктора. Обработчик `.then` вызывается асинхронно, даже если Promise
уже fulfilled. Вызов `resolve` не завершает выполнение executor как `return`.

## Standard Answer

В примере executor сразу выводит `executor`. `resolve(42)` переводит этот
Promise в fulfilled, но следующая строка executor всё равно выводит
`after resolve`. После конструктора код регистрирует `.then` и выводит `end`;
обработчик с результатом `42` выполнится позже, как микрозадача.

`resolve` с другим Promise или thenable означает принятие его будущего
результата, поэтому не всегда означает немедленный fulfilled. Тяжёлая
синхронная работа внутри executor продолжает занимать текущий поток:
создание Promise само по себе не переносит её в фон.

## Code Examples

```javascript
console.log("start");
const result = new Promise((resolve) => {
  console.log("executor");
  resolve(42);
  console.log("after resolve");
});
result.then((value) => console.log(value));
console.log("end");
// start → executor → after resolve → end → 42
```

## Pitfalls

- Не путайте синхронный вызов `.then(...)` с отложенным вызовом его обработчика.
- Если после `resolve` нужно прекратить executor, используйте явный `return`.
