---
id: js-promises-021
slug: fetch-http-error-is-not-rejection
title: Почему catch после fetch не срабатывает на HTTP 404?
topic_id: javascript-promises
concept_id: js-promise-errors
difficulty: middle
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-009
- js-promises-002
technology_version: Modern browser Fetch API and Response; HTTP status is separate from Promise state
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Using the Fetch API'
  url: https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
---

## Quick Answer

HTTP 404 — полученный HTTP-ответ, поэтому fetch обычно выполняется с объектом Response.
Для отклонения по статусу нужно проверить `response.ok` или конкретный `status`
и явно бросить ошибку. Сетевой отказ и ошибка чтения тела — отдельные причины rejection.

## Standard Answer

`response.ok` означает диапазон 200–299. Успешное получение заголовков ещё
не гарантирует, что `response.json()` сможет прочитать и разобрать тело.
Ожидать и обрабатывать нужно оба этапа.

Пример использует локально созданный Response с 404, чтобы показать проверку
без запроса к настоящему серверу. Для реального fetch та же функция вызывается
после `await fetch(url)`.

## Code Examples

```javascript
async function decode(response) {
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
const missing = new Response("missing", { status: 404 });
decode(missing).catch((error) => console.log(error.message));
// HTTP 404; сетевых запросов в этом примере нет.
```
