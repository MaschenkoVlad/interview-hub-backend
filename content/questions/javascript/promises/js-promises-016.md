---
id: js-promises-016
slug: async-function-returns-new-promise
title: Вернёт ли async-функция тот же объект Promise, который указан в return?
topic_id: javascript-promises
concept_id: js-async-await
difficulty: middle
priority: important
estimated_minutes: 2
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-003
technology_version: ECMAScript 2017+; native async functions in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: async function'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function
- title: 'MDN: Promise.resolve()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve
---

## Quick Answer

Нет: вызов async-функции возвращает новый Promise, принимающий результат возвращённого.
Совпадение будущего значения не означает совпадения ссылок.
Для native Promise того же конструктора `Promise.resolve(p)`, напротив, возвращает `p`.

## Standard Answer

Если кэширование или дедупликация используют идентичность объекта Promise,
добавление `async` к простой обёртке может изменить поведение сравнения.
С точки зрения `await` оба объекта в примере дают одинаковую строку.

Обычное значение из `return` также становится fulfilled-результатом,
а необработанный throw в теле async-функции — rejection возвращённого Promise.

## Code Examples

```javascript
const original = Promise.resolve("item");
async function wrapped() { return original; }
console.log(wrapped() === original);
console.log(Promise.resolve(original) === original);
// false → true
```
