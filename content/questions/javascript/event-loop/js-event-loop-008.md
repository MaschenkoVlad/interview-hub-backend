---
id: js-event-loop-008
slug: await-does-not-guarantee-rendering
title: Достаточно ли await Promise.resolve(), чтобы показать индикатор загрузки?
topic_id: javascript-event-loop
concept_id: js-browser-scheduling
difficulty: senior
priority: core
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- event-loop
prerequisites:
- js-promises-002
technology_version: Browser Window; native Promise and queueMicrotask; no Node.js ordering assumptions
last_verified_at: 2026-12-26
source_references:
- title: 'WHATWG HTML: Event loops'
  url: https://html.spec.whatwg.org/multipage/webappapis.html#event-loops
- title: 'MDN: await'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await
---

## Quick Answer

Нет: продолжение после такого `await` — микрозадача, а не гарантия нового кадра.
Браузер может выполнить её до следующей возможности отрисовки.
Тяжёлое вычисление после `await` всё ещё способно задержать отображение индикатора.

## Standard Answer

Изменение DOM обновляет состояние документа, но не означает немедленную
покраску экрана. Цепочка уже готовых Promise не обязана отдавать время рендерингу.
Для длительных вычислений можно вынести работу в worker или делить её на
короткие задачи; даже граница задачи не обещает отдельного кадра после каждого шага.

Пример показывает две DOM-записи, между которыми пользователь может вообще
не увидеть промежуточного текста. Наличие `await` этого не исправляет.

## Code Examples

```javascript
async function showStatus() {
  const status = document.createElement("p");
  document.body.append(status);
  status.textContent = "Loading";
  await Promise.resolve();
  status.textContent = "Done";
}
showStatus();
// В браузере с document.body: итоговый текст Done; видимость Loading не гарантирована.
```
