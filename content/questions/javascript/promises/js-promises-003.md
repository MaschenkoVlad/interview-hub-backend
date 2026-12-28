---
id: js-promises-003
slug: resolved-is-not-fulfilled
title: Может ли resolved Promise всё ещё быть pending?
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
- js-promises-001
technology_version: ECMAScript 2015+; native Promise in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise() constructor'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/Promise
- title: 'MDN: Promise.resolve()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/resolve
---

## Quick Answer

Да: resolved означает, что судьба Promise уже определена, в том числе через
принятие результата другого Promise. Если тот ещё pending, внешний тоже ждёт.
Fulfilled и rejected — конечные состояния; вместе их называют settled.

## Standard Answer

Вызов `resolve(inner)` связывает внешний Promise с `inner`, а не объявляет
готовым его значение. В примере после resolve внешний остаётся pending,
пока мы явно не завершим внутренний. Поздний вызов внешнего `reject` уже
не может изменить выбранную связь.

Для обычного значения вроде числа `resolve(12)` сразу даёт fulfilled,
но вызов зарегистрированных обработчиков всё равно отложен.

## Code Examples

```javascript
let finish;
const inner = new Promise((resolve) => { finish = resolve; });
const outer = new Promise((resolve) => resolve(inner));
outer.then((value) => console.log("outer", value));
console.log("linked");
finish(12);
// linked → outer 12; до finish внешний Promise был pending.
```
