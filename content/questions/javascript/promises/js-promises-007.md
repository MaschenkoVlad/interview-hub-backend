---
id: js-promises-007
slug: promise-branches-versus-chain
title: Чем два вызова p.then отличаются от p.then(...).then(...)?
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
- js-promises-005
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.prototype.then()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then
---

## Quick Answer

Два `.then` на одном `p` создают независимые ветки с исходным результатом `p`.
Цепочка передаёт результат первого обработчика второму.
Возвращённые из разных вызовов Promise не изменяют значение самого `p`.

## Standard Answer

Первый обработчик в примере вычисляет `8`. Соседняя ветка всё равно получает
`4`, потому что подписана на исходный `p`. Только подписчик `changed` получает
преобразованное значение.

Реакции одного Promise регистрируются по порядку. Однако асинхронная работа,
запущенная одной веткой, не становится зависимостью другой автоматически;
нужную зависимость выражают цепочкой или явной композицией.

## Code Examples

```javascript
const p = Promise.resolve(4);
const changed = p.then((value) => value * 2);
p.then((value) => console.log("branch", value));
changed.then((value) => console.log("chain", value));
// branch 4 → chain 8
```
