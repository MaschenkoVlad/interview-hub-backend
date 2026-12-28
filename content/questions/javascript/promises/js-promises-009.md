---
id: js-promises-009
slug: catch-recovers-or-rethrows
title: Продолжится ли успешная ветка после catch?
topic_id: javascript-promises
concept_id: js-promise-errors
difficulty: junior
priority: core
estimated_minutes: 2
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-008
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.prototype.catch()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/catch
---

## Quick Answer

Да, если catch вернул обычное значение или успешно завершившийся Promise.
`return` без значения также восстанавливает цепочку с `undefined`.
Чтобы сохранить отказ, обработчик должен бросить ошибку или вернуть rejected Promise.

## Standard Answer

В примере отказ заменяется запасным значением `cached`. Следующий `.then`
получает его как нормальный результат, а не как ошибку.
Такое восстановление должно быть намеренным: простое логирование в catch
с неявным return тоже поглощает ошибку для дальнейшей цепочки.

Если вызывающий код должен принять решение об отказе, после локального логирования
нужно пробросить ошибку, а на внешней границе — обработать её.

## Code Examples

```javascript
Promise.reject(new Error("offline"))
  .catch(() => "cached")
  .then((value) => console.log(value));
// cached
```
