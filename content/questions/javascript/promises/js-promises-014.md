---
id: js-promises-014
slug: promise-any-first-success
title: Как Promise.any ведёт себя при раннем отказе и при пустом входе?
topic_id: javascript-promises
concept_id: js-promise-combinators
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-012
technology_version: ECMAScript 2021+; native Promise.any and AggregateError
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.any()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/any
---

## Quick Answer

`Promise.any` ищет первое успешное выполнение, пропуская ранние отказы.
Если отклонятся все входы, результат — rejection с `AggregateError`.
Пустой вход тоже отклоняется: успешного кандидата в нём нет.

## Standard Answer

В отличие от `race`, первый отказ не выигрывает соревнование `any`.
Массив `AggregateError.errors` перечисляет причины в порядке входа,
а не по времени отказов. Pending-кандидат может удерживать общий Promise
pending, если остальные отклонились.

Успех не отменяет проигравшие операции. Пример отдельно показывает успешный
выбор и пустой вход, не полагаясь на взаимный порядок этих двух цепочек.

## Code Examples

```javascript
Promise.any([Promise.reject("unavailable"), Promise.resolve("replica")])
  .then((value) => console.log(value));
// replica

Promise.any([]).catch((error) => {
  console.log(error instanceof AggregateError, error.errors.length);
});
// true 0; это отдельная цепочка.
```
