---
id: js-promises-006
slug: missing-return-detaches-async-work
title: Почему без return вложенного Promise цепочка продолжает работу слишком рано?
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
technology_version: ECMAScript 2015+; browser timers and native Promise
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Using promises'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises
---

## Quick Answer

Цепочка ждёт только результат, который вернул обработчик.
Если он запустил асинхронную операцию и ничего не вернул, следующий шаг получает
`undefined` и не ждёт эту операцию. Её ошибка также не попадёт в catch внешней цепочки.

## Standard Answer

В примере `delayed` создаёт отдельный Promise, но первый `.then` его теряет.
Пока таймер ещё не обработан, второй `.then` уже вызывается.
Исправление — `return delayed()` либо короткая форма `.then(() => delayed())`.

Для намеренно независимой работы нужно отдельно обработать ошибки и определить,
кто отвечает за её завершение; случайно пропущенный return такой политики не задаёт.

## Code Examples

```javascript
const delayed = () => new Promise((resolve) => {
  setTimeout(() => { console.log("saved"); resolve("ok"); }, 0);
});
Promise.resolve()
  .then(() => { delayed(); })
  .then((value) => console.log("next", value));
// next undefined → saved
// С return delayed(): saved → next ok
```
