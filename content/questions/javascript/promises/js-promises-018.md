---
id: js-promises-018
slug: avoid-async-promise-executor
title: Почему async executor в new Promise легко оставляет внешний Promise pending?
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
- js-promises-001
- js-promises-016
technology_version: ECMAScript 2017+; native async functions in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise() constructor'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise
- title: 'MDN: async function'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function
---

## Quick Answer

Конструктор Promise игнорирует возвращаемое executor значение, включая его Promise.
`return` из async executor поэтому не выполняет внешний resolve.
Ошибка async executor отклоняет его собственный Promise и не передаётся внешнему автоматически.

## Standard Answer

В примере `broken` навсегда остаётся pending: никто не вызывает переданный ему
resolve или reject. Внешний `.catch` не исправил бы и ошибку в отдельном
Promise, который возвращает async executor.

Если работа уже описана через Promise, достаточно обычной async-функции.
Конструктор нужен на границе callback API; там executor обычно синхронно
регистрирует callback, который явно вызывает resolve/reject.

## Code Examples

```javascript
const broken = new Promise(async () => {
  return 8;
});
broken.then(() => console.log("never"));
async function correct() { return 8; }
correct().then((value) => console.log(value));
// Только 8; broken остаётся pending. Пример не создаёт unhandled rejection.
```
