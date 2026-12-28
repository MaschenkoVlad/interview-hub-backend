---
id: js-event-loop-003
slug: microtasks-enqueue-more-microtasks
title: Когда выполнится микрозадача, добавленная из другой микрозадачи?
topic_id: javascript-event-loop
concept_id: js-task-queues
difficulty: middle
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites:
- js-event-loop-001
technology_version: Browser Window; native Promise and queueMicrotask; no Node.js ordering assumptions
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Using microtasks in JavaScript'
  url: https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide
---

## Quick Answer

Она попадает в конец очереди микрозадач и может выполниться в том же checkpoint.
Браузер продолжает обработку до опустошения очереди, включая новые элементы.
Бесконечное пополнение очереди способно задержать таймеры и отрисовку.

## Standard Answer

После синхронного кода в очереди стоят `first` и `second`. Первый обработчик
добавляет `nested` после уже ожидающего `second`, поэтому вложенность не даёт
ему приоритет. Только после всех трёх микрозадач возможен следующий timer callback.

Рекурсивный `queueMicrotask` не подходит для разбиения тяжёлой работы ради
отзывчивости: стек может оставаться коротким, а очередь — никогда не пустеть.

## Code Examples

```javascript
queueMicrotask(() => {
  console.log("first");
  queueMicrotask(() => console.log("nested"));
});
Promise.resolve().then(() => console.log("second"));
setTimeout(() => console.log("timer"), 0);
// first → second → nested → timer
```
