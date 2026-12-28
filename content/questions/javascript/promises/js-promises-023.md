---
id: js-promises-023
slug: handled-source-can-have-unhandled-branch
title: Почему catch на исходном Promise не обрабатывает отказ соседней ветки?
topic_id: javascript-promises
concept_id: js-promise-errors
difficulty: senior
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-007
- js-promises-009
technology_version: Browser Window; native Promise and unhandledrejection reporting; host timing not fixed
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.prototype.then()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
- title: 'MDN: Window unhandledrejection event'
  url: https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event
---

## Quick Answer

Каждый `.then` возвращает отдельный Promise со своей судьбой.
Catch на исходном Promise не меняет отказ другого производного Promise.
Поэтому необработанной может оказаться ветка, хотя источник имеет catch.

## Standard Answer

Если у `.then` нет onRejected, исходная ошибка переходит в возвращённый Promise.
Ни логирование на исходном `p`, ни добавление `.finally` не поглощают этот отказ
в другой цепочке. Нужна обработка именно конечной ветки либо её возврат вызывающему коду.

В примере обе ветки обработаны. Если убрать `branch.catch`, браузер может
сообщить unhandledrejection для `branch`. Момент и формат глобального
сообщения зависят от host; это диагностика, а не замена локального восстановления.

## Code Examples

```javascript
const p = Promise.reject(new Error("missing"));
const branch = p.then((value) => value);
p.catch(() => console.log("source handled"));
branch.catch(() => console.log("branch handled"));
// source handled → branch handled; обе ветки наблюдаются отдельно.
```
