---
id: js-promises-015
slug: promise-race-does-not-cancel
title: Отменяет ли Promise.race проигравшую операцию?
topic_id: javascript-promises
concept_id: js-promise-combinators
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
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.race()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/race
---

## Quick Answer

Нет: `race` выбирает первый наблюдаемый исход, успех или отказ,
но не останавливает остальные операции. Пустой вход остаётся pending навсегда.
Таймаут через `race` ограничивает ожидание результата, а не длительность самой работы.

## Standard Answer

В примере общий результат уже выбран, но оставшуюся операцию всё ещё можно
завершить через `finish`, и её обработчик выполнится. Для реальной отмены
нужен механизм конкретного API, например AbortSignal у fetch.

Даже для готового значения `race` завершается асинхронно. При гонке с таймером
нужно отдельно очищать ненужный таймер; у Promise нет встроенной команды cancel.

## Code Examples

```javascript
let finish;
const work = new Promise((resolve) => { finish = resolve; });
work.then(() => console.log("work completed"));
Promise.race([work, Promise.resolve("stop waiting")])
  .then((value) => { console.log(value); finish(); });
// stop waiting → work completed
```
