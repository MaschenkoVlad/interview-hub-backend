---
id: js-event-loop-001
slug: promise-before-timeout
title: "Почему Promise.then выполняется раньше setTimeout(fn, 0)?"
topic_id: javascript-event-loop
concept_id: js-task-queues
difficulty: middle
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags: [javascript, event-loop, microtasks]
prerequisites: [js-promises-001]
technology_version: "Browser Window event loop; native ECMAScript Promise"
last_verified_at: 2026-12-21
source_references:
  - title: "MDN: Using microtasks in JavaScript"
    url: https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide
  - title: "WHATWG HTML: Timers"
    url: https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers
---

## Quick Answer

В браузере обработчик `.then` уже выполненного Promise ставится в очередь
микрозадач. Колбэк `setTimeout` выполняется отдельной задачей: задержка `0`
не означает немедленный вызов. После завершения текущего синхронного кода
очередь микрозадач опустошается до перехода к следующей задаче.

## Standard Answer

В примере ниже `.then` регистрируется у уже fulfilled Promise, поэтому его
реакция готова к выполнению как микрозадача. Таймер только планирует свою
задачу и не прерывает текущий код. Сначала выводятся `start` и `end`, затем
выполняется реакция Promise, после неё — колбэк таймера.

Это не правило «любой Promise всегда раньше любого таймера». Если Promise
ещё pending, его обработчик ждёт результата и может выполниться позже таймера.
Пример относится к браузеру; особенности очередей Node.js здесь не рассматриваются.

## Code Examples

```javascript
console.log("start");
setTimeout(() => console.log("timer"), 0);
Promise.resolve().then(() => console.log("promise"));
console.log("end");
// start → end → promise → timer
```

## Pitfalls

- `0` не гарантирует точное время запуска таймера.
- Микрозадачи могут добавлять новые микрозадачи; длинная цепочка задерживает
  следующие задачи и возможность обновить отображение.
