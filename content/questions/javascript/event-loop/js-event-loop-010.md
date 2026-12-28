---
id: js-event-loop-010
slug: node-nexttick-cjs-versus-esm
title: Почему порядок nextTick и Promise.then различается в CommonJS и ESM?
topic_id: javascript-event-loop
concept_id: js-node-scheduling
difficulty: senior
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites:
- js-event-loop-003
technology_version: Node.js 20+; top-level standalone .cjs versus .mjs evaluation, not REPL
last_verified_at: 2026-12-26
source_references:
- title: 'Node.js: queueMicrotask versus process.nextTick'
  url: https://nodejs.org/api/process.html#when-to-use-queuemicrotask-vs-processnexttick
---

## Quick Answer

После обычного верхнеуровневого CommonJS-кода Node.js обрабатывает nextTick
до очереди Promise/queueMicrotask. Верхнеуровневый ESM-код уже выполняется
в асинхронном контексте, поэтому поставленные им микрозадачи идут раньше nextTick.
Это различие контекста, а не другая реализация Promise.

## Standard Answer

У nextTick отдельная очередь; имя не означает «следующая фаза event loop».
В примере ниже важны именно запуск отдельного файла и его формат.
Вызов из уже выполняющейся микрозадачи тоже меняет точку наблюдения: правило
«nextTick всегда первый» слишком сильное.

Для обычного переносимого планирования микрозадач подходит `queueMicrotask`.
Рекурсивное заполнение nextTick может задержать I/O, как и бесконечная очередь микрозадач.

## Code Examples

```javascript
console.log("start");
process.nextTick(() => console.log("tick"));
queueMicrotask(() => console.log("micro"));
Promise.resolve().then(() => console.log("promise"));
// Отдельный .cjs: start → tick → micro → promise
// Тот же верхнеуровневый код в .mjs: start → micro → promise → tick
```
