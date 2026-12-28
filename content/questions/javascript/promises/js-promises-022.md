---
id: js-promises-022
slug: abortsignal-cancels-supported-operation
title: Как отменить fetch и почему для этого недостаточно отклонить другой Promise?
topic_id: javascript-promises
concept_id: js-async-coordination
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-015
- js-promises-021
technology_version: Modern browser Fetch API with AbortController; default abort reason, no custom reason
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: AbortController.abort()'
  url: https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort
- title: 'MDN: Using the Fetch API'
  url: https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
---

## Quick Answer

Передайте fetch `controller.signal` и вызовите `controller.abort()`.
Операцию отменяет поддерживающий сигнал API, а не сам объект Promise.
Отклонение соседнего Promise в `race` не посылает fetch команду остановиться.

## Standard Answer

При отмене без собственной причины fetch отклоняется с `AbortError`.
Уже отменённый signal нельзя вернуть в исходное состояние: для нового запроса
нужен новый controller. Если заголовки уже получены, отмена может прервать
ещё не прочитанное тело; завершённую операцию она не откатывает.

В примере сигнал отменён до вызова, поэтому fetch отклоняется без отправки
запроса. В общем случае отмена клиента не гарантирует откат действий сервера.

## Code Examples

```javascript
const controller = new AbortController();
controller.abort();
fetch("https://example.invalid/data", { signal: controller.signal })
  .catch((error) => console.log(error.name));
// AbortError в браузере с native fetch; signal уже отменён.
```
