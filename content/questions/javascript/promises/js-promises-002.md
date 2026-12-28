---
id: js-promises-002
slug: await-fulfilled-promise
title: "Продолжается ли async-функция синхронно после await готового Promise?"
topic_id: javascript-promises
concept_id: js-async-await
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags: [javascript, promises, async-await]
prerequisites: [js-promises-001]
technology_version: "ECMAScript 2017+; native async functions in modern browsers"
last_verified_at: 2026-12-21
source_references:
  - title: "MDN: async function"
    url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function
  - title: "MDN: await"
    url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await
---

## Quick Answer

Нет: даже `await` уже fulfilled Promise приостанавливает текущую async-функцию.
Вызывающий код продолжает работу, а продолжение функции выполняется позже
через микрозадачу. Синхронный участок до первого достигнутого `await`, включая
вычисление его аргумента, выполняется сразу.

## Standard Answer

Вызов `read()` сначала выводит `before await`. На `await` функция отдаёт
управление вызывающему коду, поэтому тот выводит `caller`. Затем функция
возобновляется с результатом `7` и выводит `after await`. Замена
`await Promise.resolve(7)` на `await 7` сохраняет этот порядок.

`await` приостанавливает конкретную функцию, а не весь поток. При этом
синхронная работа при вычислении аргумента `await` не становится фоновой.
Вызов async-функции возвращает Promise; он завершается результатом её
`return` или отклоняется при необработанной ошибке.

## Code Examples

```javascript
async function read() {
  console.log("before await");
  const value = await Promise.resolve(7);
  console.log("after await", value);
}
read();
console.log("caller");
// before await → caller → after await 7
```

## Pitfalls

- `async` не откладывает всё тело функции до микрозадачи.
- `await` не гарантирует, что браузер успеет перерисовать страницу:
  продолжения могут выполняться в том же опустошении очереди микрозадач.
