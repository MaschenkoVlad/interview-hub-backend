---
id: js-promises-008
slug: then-second-handler-does-not-catch-first
title: Поймает ли второй аргумент then исключение из первого аргумента?
topic_id: javascript-promises
concept_id: js-promise-errors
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
- title: 'MDN: Promise.prototype.then()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
- title: 'MDN: Promise.prototype.catch()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/catch
---

## Quick Answer

Нет: оба аргумента реагируют на один исходный Promise, и выбирается один из них.
Исключение из onFulfilled отклоняет уже новый Promise, возвращённый `.then`.
Обработать его можно последующим `.catch`.

## Standard Answer

При fulfilled-результате запускается только первый callback. Если он бросает
ошибку, исполнение не переключается на соседний onRejected. Поэтому
`p.then(success, failure)` и `p.then(success).catch(failure)` имеют разную область
обработки ошибок.

Второй вариант охватывает и rejection исходного `p`, и ошибку `success`.
Ошибка самого `failure` тоже потребует обработки дальше по цепочке.

## Code Examples

```javascript
Promise.resolve("input")
  .then(
    () => { throw new Error("transform"); },
    () => console.log("same then")
  )
  .catch((error) => console.log("later catch", error.message));
// later catch transform; same then не выводится.
```
