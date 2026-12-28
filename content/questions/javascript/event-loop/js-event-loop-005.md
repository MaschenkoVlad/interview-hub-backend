---
id: js-event-loop-005
slug: timer-delay-is-not-deadline
title: Гарантирует ли setTimeout точное время вызова?
topic_id: javascript-event-loop
concept_id: js-browser-scheduling
difficulty: middle
priority: core
estimated_minutes: 2
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites:
- js-event-loop-002
technology_version: Browser Window; WHATWG HTML timer nesting rules, not Node.js timers
last_verified_at: 2026-12-26
source_references:
- title: 'WHATWG HTML: Timers'
  url: https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers
---

## Quick Answer

Нет: delay задаёт ожидание перед постановкой задачи таймера, а не точный срок исполнения.
Занятый поток и другие задачи могут отложить callback.
Для глубоко вложенных браузерных таймеров применяется минимум 4 мс.

## Standard Answer

В HTML алгоритме при `nestingLevel > 5` задержка меньше 4 мс повышается до 4 мс.
Это вложенность постановки таймеров, а не число любых вызовов `setTimeout` в программе.
Среда также может увеличивать задержки для экономии ресурсов.

Ни задержка `0`, ни отрицательное значение не позволяют callback прервать
текущий синхронный код. Не проверяйте корректность программы через равенство
измеренного времени переданному delay.

## Code Examples

```javascript
const started = performance.now();
setTimeout(() => {
  console.log("elapsed", performance.now() - started);
}, 0);
console.log("scheduled");
// scheduled → elapsed <измеренное число>; конкретное число не гарантировано.
```
