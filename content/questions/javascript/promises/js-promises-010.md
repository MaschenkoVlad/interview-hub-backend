---
id: js-promises-010
slug: finally-preserves-result-unless-it-fails
title: Когда finally меняет результат Promise?
topic_id: javascript-promises
concept_id: js-promise-errors
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-009
technology_version: ECMAScript 2018+; native Promise.prototype.finally
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.prototype.finally()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/finally
---

## Quick Answer

Успешный finally обычно сохраняет исходное значение или причину отказа.
Его обычное возвращённое значение игнорируется, но возвращённый Promise ожидается.
Если cleanup бросит ошибку или вернёт rejected Promise, новый отказ заменит исходный результат.

## Standard Answer

Callback не получает ни значение, ни ошибку: он предназначен для общего
завершения работы. В примере число `99` не заменяет `17`, но следующая ошибка
cleanup отклоняет цепочку.

Если cleanup асинхронный, его Promise нужно вернуть. Иначе цепочка не узнает
ни о длительности cleanup, ни о его ошибке. Сам вызов `.finally` возвращает
новый Promise, который тоже нужно наблюдать.

## Code Examples

```javascript
Promise.resolve(17)
  .finally(() => 99)
  .then((value) => console.log(value))
  .finally(() => { throw new Error("cleanup"); })
  .catch((error) => console.log(error.message));
// 17 → cleanup
```
