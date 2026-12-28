---
id: js-promises-005
slug: then-result-adopts-handler-return
title: Как возвращённое из then значение определяет следующий Promise?
topic_id: javascript-promises
concept_id: js-promise-chaining
difficulty: middle
priority: core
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
- title: 'MDN: Promise.prototype.then()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
- title: 'MDN: Promise.resolve()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve
---

## Quick Answer

`.then` возвращает новый Promise. Обычное возвращённое значение становится
его результатом, а возвращённый Promise или thenable принимается по результату.
Исключение обработчика превращается в rejection нового Promise.

## Standard Answer

В примере первый обработчик преобразует число, второй возвращает Promise,
а третий получает уже его значение. Не возникает вложенного результата,
который нужно раскрывать несколькими `await`.

Отсутствие `return` даёт `undefined`. Если вместо функции передан невызываемый
аргумент, он игнорируется: fulfilled-значение проходит дальше, а необработанный
rejection распространяется по цепочке.

## Code Examples

```javascript
Promise.resolve(6)
  .then((value) => value * 2)
  .then((value) => Promise.resolve(value + 1))
  .then((value) => console.log(value));
// 13
```
