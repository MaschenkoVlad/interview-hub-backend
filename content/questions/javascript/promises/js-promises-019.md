---
id: js-promises-019
slug: foreach-does-not-await-callbacks
title: Почему await массива.forEach(async ...) не ждёт обработчики?
topic_id: javascript-promises
concept_id: js-async-await
difficulty: middle
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-002
technology_version: ECMAScript 2017+; native async functions in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Array.prototype.forEach()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/forEach
---

## Quick Answer

`forEach` игнорирует возвращаемые callback значения и сам возвращает `undefined`.
`await` этого результата не собирает Promise обработчиков.
Для последовательной работы нужен цикл `for...of` с await, для совместного ожидания — `Promise.all` и `map`.

## Standard Answer

Даже если случайный пример с готовыми Promise выглядит правильным, контракт
`forEach` не даёт ожидания завершения и сбора ошибок. Операции могут продолжаться
после выхода из внешней функции.

В примере ниже контрольный Promise задерживает callback до явного `release`.
Поэтому видно, что `await forEach` уже закончился, а обработчик ещё ждёт.
Ошибки таких callback следует обрабатывать в возвращаемой и ожидаемой цепочке.

## Code Examples

```javascript
async function demonstrate() {
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  await [1].forEach(async () => {
    await gate;
    console.log("item done");
  });
  console.log("forEach returned");
  release();
}
demonstrate();
// forEach returned → item done
```
