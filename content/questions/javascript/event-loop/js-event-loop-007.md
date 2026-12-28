---
id: js-event-loop-007
slug: animation-frame-before-paint
title: Означает ли callback requestAnimationFrame, что кадр уже нарисован?
topic_id: javascript-event-loop
concept_id: js-browser-scheduling
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites: []
technology_version: Browser Window with requestAnimationFrame; background tabs may pause callbacks
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: requestAnimationFrame()'
  url: https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame
---

## Quick Answer

Нет: callback вызывается перед следующим repaint, а не после него.
Он удобен для подготовки визуального состояния к кадру.
Один вызов планирует один callback, а фиксированный интервал 16 мс не гарантирован.

## Standard Answer

Частота зависит от дисплея и условий работы браузера. В фоне callbacks могут
приостанавливаться. Для движения с постоянной скоростью используют timestamp,
а не прибавляют одинаковое расстояние на каждом вызове.

В примере запрашивается второй callback явно. Измеренный промежуток между
timestamps нельзя использовать как доказательство, что конкретный пиксель уже
показан пользователю. Тяжёлая работа внутри callback задерживает подготовку кадра.

## Code Examples

```javascript
requestAnimationFrame((firstTime) => {
  requestAnimationFrame((secondTime) => {
    console.log("frame interval", secondTime - firstTime);
  });
});
// Один вывод при выполнении обоих callbacks; значение не обязано быть 16.
```
