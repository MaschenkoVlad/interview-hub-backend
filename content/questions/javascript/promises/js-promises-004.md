---
id: js-promises-004
slug: promise-first-resolution-wins
title: Что произойдёт при нескольких вызовах resolve и reject?
topic_id: javascript-promises
concept_id: js-promise-execution
difficulty: junior
priority: core
estimated_minutes: 2
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-001
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise() constructor'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise
---

## Quick Answer

Для одной пары resolve/reject учитывается только первый вызов.
Последующие попытки сменить результат ничего не делают, но окружающий код
продолжает выполняться. Один Promise описывает один итог, а не поток событий.

## Standard Answer

В примере сохраняется значение `first`; второй resolve и reject его не заменяют.
Тот же принцип действует, если первый resolve принимает ещё pending Promise:
внешний уже связан с ним, хотя итог пока неизвестен.

Синхронное исключение executor после первого resolve также не меняет результат.
Это не делает последующие побочные эффекты безопасными: нужный выход из функции
всё равно следует оформить через `return`.

## Code Examples

```javascript
new Promise((resolve, reject) => {
  resolve("first");
  reject(new Error("late"));
  resolve("second");
  console.log("executor continues");
}).then((value) => console.log(value));
// executor continues → first
```
