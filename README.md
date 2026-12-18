# opencode-kaggle-models

Ноутбук для запуска [OpenCode 2](https://opencode.ai) в Kaggle с моделями Kaggle Model Proxy
через локальный SSE-бридж: видит шаги агента в реальном времени и пишет лог действий.

**Актуальная версия:** [v0.7.2](v0.7.2/) —
[ноутбук](v0.7.2/opencode-kaggle-models.v0.7.2.ipynb) ·
[подробное описание и запуск](v0.7.2/README.md).
Навык `github-issues`: полный цикл работы с issue, команда `create` для новых issue и
повторное ревью уже открытого PR (комментарии с датами, `comments --since`, `pr-update`).

Запуск: загрузить ноутбук в Kaggle Notebook и выполнить ячейки по порядку (Run All);
задача для проверки — создание и запуск `hello.py`.

## Версии

| Версия | Ноутбук | Что появилось |
| --- | --- | --- |
| [v0.7.2](v0.7.2/) | [ipynb](v0.7.2/opencode-kaggle-models.v0.7.2.ipynb) · [README](v0.7.2/README.md) | Повторное ревью PR: даты комментариев, `comments --since`, `pr-update`, продолжение в той же ветке; `create` перенесён из v0.7.1 |
| [v0.7.1](v0.7.1/) | [ipynb](v0.7.1/opencode-kaggle-models.v0.7.1.ipynb) · [README](v0.7.1/README.md) | Команда `create`: новые issue моделью, защита от дублей, dry-run, отказ доступа |
| [v0.7.0](v0.7.0/) | [ipynb](v0.7.0/opencode-kaggle-models.v0.7.0.ipynb) · [README](v0.7.0/README.md) | Скилл работы с GitHub issues: issue → ветка → коммит → push → PR → комментарий |
| [v0.6.0](v0.6.0/) | [ipynb](v0.6.0/opencode-kaggle-models.v0.6.0.ipynb) · [README](v0.6.0/README.md) | Учёт токенов и фактической стоимости, `show_usage`, журнал `opencode_kaggle_usage.json` |
| [v0.4.0](v0.4.0/) | [ipynb](v0.4.0/opencode-kaggle-models.v0.4.0.ipynb) · [README](v0.4.0/README.md) | Живой вывод агента и лог действий бриджа `bridge_activity.log` |

Старые версии сохраняются в своих папках — ничего не удаляется.
