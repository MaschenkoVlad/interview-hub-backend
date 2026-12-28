---
id: js-promises-012
slug: promise-all-order-and-fail-fast
title: Как Promise.all упорядочивает результаты и реагирует на отказ?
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
- js-promises-005
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.all()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all
---

## Quick Answer

При успехе `Promise.all` возвращает значения в порядке входа, а не завершения.
При первом наблюдаемом отказе общий Promise отклоняется.
Остальные операции автоматически не отменяются.

## Standard Answer

В примере второй результат готов сразу, первый — только после `finish`,
но массив сохраняет входной порядок. Если любой вход никогда не завершится,
а остальные не отклонятся, общий результат тоже останется pending.

Для пустого массива общий Promise уже fulfilled со значением `[]`; его `.then`
всё равно вызывается асинхронно. Вызовы функций внутри массива запускают работу
при вычислении аргументов, а не по команде от `all`.

## Code Examples

```javascript
let finish;
const slow = new Promise((resolve) => { finish = resolve; });
Promise.all([slow, Promise.resolve("ready")])
  .then((values) => console.log(values.join(",")));
finish("late");
// late,ready
```
