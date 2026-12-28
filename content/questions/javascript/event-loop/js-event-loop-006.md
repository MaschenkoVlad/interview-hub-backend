---
id: js-event-loop-006
slug: browser-task-sources-not-global-fifo
title: Есть ли в браузере единая FIFO-очередь для всех задач?
topic_id: javascript-event-loop
concept_id: js-browser-scheduling
difficulty: senior
priority: important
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
- title: 'WHATWG HTML: Event loops'
  url: https://html.spec.whatwg.org/multipage/webappapis.html#event-loops
---

## Quick Answer

Нет: event loop может иметь несколько task queues, связанных с разными task sources.
Браузер выбирает очередь с доступной задачей по своим правилам.
Поэтому порядок регистрации таймера и сообщения сам по себе не задаёт общий порядок их callback.

## Standard Answer

Источник группирует связанные задачи и сохраняет требуемое для них упорядочивание.
Но из этого нельзя вывести общий FIFO для таймеров, пользовательского ввода
и сообщений. Микрозадачи обрабатываются отдельной очередью на checkpoints.

В примере гарантировано, что синхронный вывод будет первым. Универсальный
порядок `timer` и `message` без дополнительных предпосылок обещать нельзя.

## Code Examples

```javascript
const channel = new MessageChannel();
channel.port1.onmessage = () => {
  console.log("message");
  channel.port1.close();
  channel.port2.close();
};
setTimeout(() => console.log("timer"), 0);
channel.port2.postMessage("ready");
console.log("sync");
// sync первым; относительный порядок timer/message не фиксируем.
```
