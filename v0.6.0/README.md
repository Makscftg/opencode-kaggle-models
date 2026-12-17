# OpenCode × Kaggle Model Proxy — v0.6.0

**Файл:** [`opencode-kaggle-models.v0.6.0.ipynb`](opencode-kaggle-models.v0.6.0.ipynb) ·
лог проверочного прогона: [`e2e_run_v0.6.0.log`](e2e_run_v0.6.0.log)

## Что нового: учёт токенов и стоимости

Model Proxy в каждом ответе возвращает `usage` с токенами и **фактической стоимостью**:

```json
"usage": {"prompt_tokens": 3340, "completion_tokens": 41, "total_tokens": 3381,
          "prompt_tokens_details": {"cached_tokens": 1293},
          "cost": {"input_tokens_cost_nanodollars": 16749200,
                   "output_tokens_cost_nanodollars": 1640000}}
```

Стоимость считается как сумма всех `*_nanodollars` (1 $ = 10⁹). Это работает и для
`/chat/completions`, и для `/responses` (astra). Бридж сохраняет `cost` и детали
токенов при переводе ответа Responses → Chat.

### Нарастающий итог после каждого ответа модели

```text
[usage] gpt-6.3-astra +3381 tok (in 3340, out 41, cached 1293) $0.0185 | demo gpt-6.3-astra: 3381 tok / $0.0185 (1 req) | всего: 41.4k tok / $0.1035 (10 req)
[usage] gpt-6.3-astra +3421 tok (in 3401, out 20, cached 1354) $0.0177 | demo gpt-6.3-astra: 6802 tok / $0.0363 (2 req) | всего: 44.8k tok / $0.1212 (11 req)
[usage] итог запуска «demo gpt-6.3-astra»: 10.3k tok / $0.0544 (3 req) (in 10.2k, out 92, cached 4036, reasoning 0) | всего за сессию: 48.3k tok / $0.1393 (12 req)
```

В строке три части: прирост за ответ, итог текущего запуска и общий итог за сессию ноутбука.
Кроме того, стоимость каждого ответа видна в `[activity]` (`cost=$0.0185`) и в
`bridge_activity.log`.

### Где ещё видны токены и стоимость

| Где | Что |
| --- | --- |
| Preflight (раздел 4) | `Preflight потратил: 863 tok / $0.0058 (3 req)` |
| `run_opencode(...)` | Итог запуска; в результате есть поля `requests`, `tokens`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `usage_label` |
| Демо (раздел 10) | Колонки `requests`, `tokens`, `cost_usd` в `results_df` и `opencode_kaggle_results.json`, плюс строка `Демо потратило: …` |
| **Раздел 12 (новый)** | `show_usage(by="model")` и `show_usage(by=("run","model"))`: таблицы со строкой «ИТОГО» |
| Продолжение задачи (ячейка 23) | Сводка `show_usage(by=("run","model"))` после follow-up |
| `WORK_ROOT/opencode_kaggle_usage.json` | Полный журнал (по записи на каждый ответ) и итоги |

Отдельные запуски различаются по `title` у `run_opencode` (поле `run`). Запросы
preflight помечаются как `preflight`.

### API для своих задач

- `USAGE_LEDGER` — сырой журнал: `time, run, model, api, prompt, completion, total,
  cached, reasoning, cost_nd, cost_source`;
- `usage_records(run=None, model=None)` — фильтр по журналу;
- `usage_table(by=("model",), run=None)` — `DataFrame` со строкой «ИТОГО»;
- `show_usage(by=..., run=...)` — печать сводки и сохранение журнала в JSON.

### Настройки (ячейка 2)

| Переменная | Смысл |
| --- | --- |
| `USAGE_PRINT_EACH` | `True` — строка `[usage]` после каждого ответа; `False` — учёт идёт, но печатаются только итоги |
| `MODEL_PRICES_USD_PER_MTOK` | Запасные цены (`{"model": {"input": $/1M, "output": $/1M}}`). Используются, только если прокси не прислал `usage.cost`; такая стоимость помечается `~` |

### Ограничения

- Не учитывается kbench smoke-задача (раздел 3): она обращается к модели через `kbench`, а не через бридж.
- Учитываются только успешные ответы (HTTP 200). За запросы с ошибкой прокси обычно не
  списывает деньги, а `usage` в них нет.
- Служебные запросы OpenCode (например, генерация заголовка сессии без `--title`)
  тоже идут через бридж и попадают в учёт: это реальные расходы.

## Проверка (реальный Model Proxy, OpenCode v2.5.1)

| model | tools | success | requests | tokens | cost_usd |
| --- | --- | --- | --- | --- | --- |
| anthropic/claude-opus-5-5@default | native | True | 3 | 22 502 | 0.0479 |
| google/gemini-4-neon | native | True | 3 | 14 629 | 0.0313 |
| openai/gpt-6.3-astra | responses | True | 3 | 10 269 | 0.0544 |

Вся сессия вместе с preflight: 12 запросов, 48 263 токена, **$0.1393**.

Остальное (исправление astra через Responses API, запуск, настройки) не менялось — см.
[README v0.5.0](../v0.5.0/README.md) и [README v0.4.0](../v0.4.0/README.md).
