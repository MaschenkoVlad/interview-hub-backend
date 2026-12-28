---
id: js-event-loop-002
slug: synchronous-code-runs-to-completion
title: Может ли готовая микрозадача прервать синхронный цикл?
topic_id: javascript-event-loop
concept_id: js-task-queues
difficulty: junior
priority: core
estimated_minutes: 2
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites: []
technology_version: Browser Window; native Promise and queueMicrotask; no Node.js ordering assumptions
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: JavaScript execution model'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model
---

## Quick Answer

Нет: в одном JavaScript agent текущий синхронный участок выполняется до завершения.
Готовые реакции Promise не вклиниваются между его инструкциями.
Долгий цикл поэтому задерживает и микрозадачи, и обработку пользовательского ввода.

## Standard Answer

В примере реакция уже поставлена в очередь, но цикл и следующий `console.log`
завершатся раньше неё. Это свойство run-to-completion, а не обещание, что
синхронная работа будет быстрой. Promise вокруг вычисления не создаёт новый поток.

Оговорка относится к очередям одного agent: worker может работать независимо.
Вызванная вами обычная функция или синхронный обработчик события выполняется
в текущем стеке; это не прерывание со стороны очереди.

## Code Examples

```javascript
let total = 0;
Promise.resolve().then(() => console.log("reaction", total));
for (let i = 1; i <= 4; i += 1) total += i;
console.log("sync", total);
// sync 10 → reaction 10
```
