---
id: js-promises-013
slug: allsettled-outcome-records
title: Когда нужен Promise.allSettled вместо Promise.all?
topic_id: javascript-promises
concept_id: js-promise-combinators
difficulty: middle
priority: important
estimated_minutes: 3
status: review
content_revision: 1
tags:
- javascript
- promises
prerequisites:
- js-promises-012
technology_version: ECMAScript 2020+; native Promise.allSettled
last_verified_at: 2026-12-26
source_references:
- title: 'MDN: Promise.allSettled()'
  url: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/allSettled
---

## Quick Answer

`allSettled` нужен, когда важно получить итог каждого входа, включая отказы.
Он ждёт все входные Promise и возвращает записи `status` плюс `value` или `reason`
в исходном порядке. Rejection отдельной операции не превращает этот отчёт в rejection.

## Standard Answer

В примере у успешного элемента читается `value`, у неуспешного — `reason`.
Это разные варианты записи, а не одинаковые объекты со всеми полями.
Обработчик отчёта должен явно выбрать, допустим ли частичный успех для продукта.

Пустой вход даёт fulfilled `[]`; незавершающийся вход заставит ждать весь отчёт.
Гарантия относится к результатам входов: ошибка самого перебора некорректного
iterable всё ещё может отклонить общий Promise.

## Code Examples

```javascript
Promise.allSettled([Promise.resolve("saved"), Promise.reject("denied")])
  .then((results) => {
    for (const result of results) {
      console.log(result.status,
        result.status === "fulfilled" ? result.value : result.reason);
    }
  });
// fulfilled saved → rejected denied
```
