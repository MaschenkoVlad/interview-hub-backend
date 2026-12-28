---
id: js-promises-017
slug: return-await-inside-try-catch
title: Зачем return await внутри try/catch, если можно вернуть Promise?
topic_id: javascript-promises
concept_id: js-async-await
difficulty: senior
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-002
- js-promises-009
technology_version: ECMAScript 2017+; native async functions in modern browsers and Node.js
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: await'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await
- title: 'MDN: async function'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function
---

## Quick Answer

`return await operation()` позволяет локальному catch перехватить rejection операции.
Простой `return operation()` передаёт Promise наружу: его последующий отказ
не бросается внутри этого try. Синхронный throw при самом вызове operation
локальный catch поймает в обоих вариантах.

## Standard Answer

В примере `failed()` возвращает rejected Promise, а не бросает синхронно.
У `direct` ошибка уходит вызывающему коду; `handled` преобразует её в fallback.
Это различие области обработки, а не косметика записи.

Правило «return await всегда лишний и медленный» неверно. Для этого вопроса
важна семантика ошибок; оценка производительности требует конкретной среды
и измерений, а не подсчёта ключевых слов.

## Code Examples

```javascript
const failed = () => Promise.reject(new Error("offline"));
async function direct() {
  try { return failed(); } catch { return "fallback"; }
}
async function handled() {
  try { return await failed(); } catch { return "fallback"; }
}
Promise.all([direct().catch(() => "outer catch"), handled()])
  .then((values) => console.log(values.join(",")));
// outer catch,fallback
```
