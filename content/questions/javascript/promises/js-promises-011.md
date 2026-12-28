---
id: js-promises-011
slug: thenable-assimilation
title: Почему Promise.resolve может вызвать then у обычного объекта?
topic_id: javascript-promises
concept_id: js-promise-chaining
difficulty: senior
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-003
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.resolve()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve
- title: 'MDN: Promise() constructor'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise
---

## Quick Answer

Объект с вызываемым свойством `then` считается thenable.
Promise принимает его будущий результат через этот метод, а не выдаёт сам объект
как fulfilled-значение. Проверки `instanceof Promise` для такой совместимости недостаточно.

## Standard Answer

Метод `then` в примере вызывается асинхронно с функциями resolve/reject;
подписчик в конце получает строку `accepted`. Доступ к свойству `then` при этом
может быть синхронным, поэтому getter способен вызвать побочный эффект или ошибку.

Для обычного native Promise того же конструктора `Promise.resolve(p)` возвращает
сам `p`. Объект с невызываемым `then`, например числом, принимается как обычное
значение. Самоссылочные thenables создавать не следует.

## Code Examples

```javascript
const foreign = {
  then(resolve) {
    console.log("thenable");
    resolve("accepted");
  }
};
Promise.resolve(foreign).then((value) => console.log(value));
console.log("sync");
// sync → thenable → accepted
```
