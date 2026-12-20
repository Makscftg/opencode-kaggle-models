# v0.7.2 — повторное ревью

> **Актуальная версия — `v0.7.2`.** `v0.7.1` и более ранние папки — архив: не правьте их, все изменения вносите только в `v0.7.2`.

После list и prs агент читает show с датами всех комментариев. При свежих замечаниях он возвращается в ветку PR, проверяет исправления и пушит в неё. Без новых замечаний открытый PR пропускается.

Пример для issue 8 и PR 9 (`GH` — путь к gh_issues.py):
```bash
python3 "$GH" show 8
python3 "$GH" comments 8 --since 2026-01-01T00:00:00Z
git checkout issue-8-github-issues-create-issue
# После проверки и коммита:
python3 "$GH" push
python3 "$GH" pr-update 9 --body-file pr.md
python3 "$GH" comment 8 --body-file report.md
```
Фильтр выбирает даты создания строго позже указанной. PATCH заменяет описание целиком: сохраните Closes #8. В отчёт включите html_url из JSON.

### Команда `create`
Если для решения задачи нужно завести issue (и у токена есть Issues: write):
`python3 "$GH" create --title "..." --body-file /tmp/issue.md [--priority p2] [--label X] [--dry-run]`.
По умолчанию лейблы не добавляются. `--label`/`--priority` указывайте, только если такой лейбл есть в репозитории: скрипт сверяется с `GET /labels`, отсутствующие не отправляет и сообщает о них в `warnings` (в sandbox `Makscftg/card1000` лейбла `priority:p2` нет).
Повтор с похожим заголовком вернёт `duplicate` и ссылку на существующую issue. Похожие закрытые issue тоже учитываются: вернётся `ok: false` и `closed_duplicates` со ссылками, новая issue не создаётся (создать всё же — `--allow-closed-duplicate`). При отказе доступа — `ok: false`.
В `GITHUB_DRY_RUN=1` команды `pr`, `comment`, `pr-update` печатают `[dry-run] ...` без URL — ничего не создано.
Секреты в заголовке/теле запрещены.

# OpenCode × Kaggle Model Proxy — v0.7.2

**Файл:** [`opencode-kaggle-models.v0.7.2.ipynb`](opencode-kaggle-models.v0.7.2.ipynb)

## Бюджет Model Proxy

В ячейке 2 задаются `MODEL_CONTEXT_LIMIT = 120000` и `MODEL_OUTPUT_LIMIT = 8196`. Прокси резервирует квоту по `max_output_tokens`. Перед задачей GitHub выводятся расходы сессии и резерв на вывод (в долларах при заданном тарифе `MODEL_PRICES_USD_PER_MTOK`, иначе в токенах). Ввод оплачивается отдельно. При `quota_error=True` уменьшите лимит вывода и пересоберите конфиг, смените модель или дождитесь сброса квоты.

## Что нового: навык работы с GitHub issues

Скилл OpenCode `github-issues` учит модель полному циклу работы с репозиторием:

```text
issues → отдельная ветка issue-N-<slug> → исправление и проверка → коммит "Fix #N: …"
       → push → pull request (Closes #N) → комментарий в issue с результатом и ссылкой на PR
```

Если задачу решить не удалось, PR не создаётся: агент пишет в issue, что проверил и что
выяснил.

### Из чего состоит

| Файл | Роль |
| --- | --- |
| `skills/github-issues/SKILL.md` | Инструкция для модели: порядок работы, шаблоны PR и комментария, запреты (не коммитить в main, без merge/force-push, не трогать токен) |
| `skills/github-issues/scripts/gh_issues.py` | Клиент GitHub на чистом REST API (gh CLI не нужен): `create`, `list`, `show N`, `comments N`, `branch N`, `push`, `pr N`, `pr-update N`, `comment N`, `prs` |
| Раздел 12 ноутбука | Установка скилла в `~/.config/opencode/skills/`, токен из Kaggle Secrets, `clone_repo`, `run_issue_task` |

Файлы скилла встроены в ячейку ноутбука, поэтому ноутбук самодостаточен. Скилл можно
вызвать и из своей задачи (раздел 11), написав в промпте `@github-issues`.

### Как запустить

1. Создайте fine-grained токен GitHub с доступом к нужному репозиторию:
   *Contents*, *Pull requests*, *Issues* — **Read and write**.
2. В Kaggle: **Add-ons → Secrets → `GITHUB_TOKEN`**, включите секрет для ноутбука.
3. В разделе 12 задайте `GITHUB_REPO = "owner/name"`, при желании `GITHUB_ISSUE = 12`
   и `ISSUE_MODEL`, затем поставьте `RUN_ISSUES = True`.
4. Первый прогон оставьте с `GITHUB_DRY_RUN = True`: push, PR и комментарии только
   печатаются. Если всё устраивает, поставьте `False`.
5. Если задача требует работы в отдельном тестовом репозитории (интеграционный прогон),
   задайте `GITHUB_SANDBOX_REPO = "owner/sandbox"`. Значение печатается при установке
   скилла, передаётся агенту через окружение и добавляется в промпт. `None` (по умолчанию) —
   агент работает с `GITHUB_REPO`; если issue требует другой репозиторий, а он не задан,
   агент не создаёт ветку и PR, а просит в issue точный `owner/repo`.

Из кода: `run_issue_task("owner/name", issue=12, model="openai/gpt-6.3-astra")`.
Без `issue` агент пройдёт по открытым issues (до `limit=3`), по одной ветке и одному PR
на каждую задачу.

### Бесплатная модель OpenCode (`USE_FREE_MODEL`)

В среде Kaggle без ключа Console доступны модели провайдера `opencode` (`opencode/...-free`).
Их можно использовать для задач по issues, не расходуя квоту Model Proxy.

| Настройка (раздел 12) | По умолчанию | Смысл |
| --- | --- | --- |
| `USE_FREE_MODEL` | `False` | `True` — агент работает на free-модели вместо `ISSUE_MODEL` |
| `FREE_MODEL` | `"opencode/hy4-flash-free"` | основная free-модель |
| `FREE_MODEL_FALLBACKS` | deepseek-v4.1-flash-free, mimo-v2.6-flash-free, … | запасные ID |

- При `False` поведение прежнее: модель из `MODELS_TO_TEST`/`ISSUE_MODEL`, провайдер `kaggle`.
- При `True` модель не добавляется в конфиг провайдера `kaggle`, ref `opencode/<id>` передаётся
  как есть. Перед задачей доступность проверяется заново через `opencode --standalone models`:
  берётся первая доступная из `[FREE_MODEL, *FREE_MODEL_FALLBACKS]`, выбор печатается. Если
  ни одна не доступна — ошибка до клонирования и запуска агента, в GitHub ничего не пишется.
- Ограничения: запросы идут мимо локального бриджа и не попадают в `USAGE_LEDGER` (нет учёта
  токенов и стоимости); у бесплатных моделей дневные лимиты; автоматического переключения
  на free-модель при `quota_error` нет — флаг ставится вручную.

### Безопасность токена

- Токен читается из env или Kaggle Secrets и записывается в
  `~/.config/opencode/github_token` (права 600). В окружение агента он не попадает
  (`SCRUB_AGENT_ENV`): агент получает только путь к файлу.
- `push` передаёт токен временным HTTP-заголовком (`GIT_CONFIG_*`). Он не сохраняется
  ни в URL remote, ни в `.git/config`.
- Скрипт и скилл запрещают печатать токен. В проверочных прогонах токена нет ни в логах,
  ни в `bridge_activity.log`, ни в git config.
- Это защита от случайной утечки, а не изоляция: агент работает под тем же пользователем.
  Выдавайте токен только на нужный репозиторий.

## Проверка (реальный Model Proxy + мок GitHub API + локальный bare-репозиторий)

### Реальная проверка create (v0.7.2)

Без `--priority` скрипт не отправляет `priority:p2`. Дважды выполнено:
```bash
GITHUB_DRY_RUN=0 python3 "$GH" --repo Makscftg/card1000 create --title 'create v072 smoke c743b2e1' --body 'Temporary integration check for opencode-kaggle-models #8'
```
```jsonl
{"number":2,"ok":true,"url":"https://github.com/Makscftg/card1000/issues/2"}
{"duplicate":true,"number":2,"ok":true,"url":"https://github.com/Makscftg/card1000/issues/2"}
```
[Тестовая задача](https://github.com/Makscftg/card1000/issues/2) закрыта через `api` скрипта (PATCH → `closed`). Для повторной проверки используйте уникальный заголовок: поиск дублей учитывает только открытые задачи.

### Лейблы в create (issue #14)

Сам GitHub при несуществующем лейбле **не** отвечает 422: при push-доступе он молча создаёт лейбл ([card1000#3](https://github.com/Makscftg/card1000/issues/3) получила `priority:p2`, лейбл потом удалён). Поэтому скрипт отправляет только существующие лейблы:
```bash
GITHUB_DRY_RUN=0 python3 "$GH" --repo Makscftg/card1000 create --title "safe labels smoke 1797604506" --body "..." --priority p2 --label bug
```
```json
{"ok": true, "number": 4, "url": "https://github.com/Makscftg/card1000/issues/4", "labels": ["bug"], "warnings": ["лейблы не найдены в Makscftg/card1000 и не добавлены: priority:p2"]}
```
Без флагов: `{"ok": true, "number": 5, ..., "labels": []}`. Тестовые #3–#5 закрыты. Замечание: повтор через ~1 с не нашёл #4 как дубль — список issue в GitHub обновляется с задержкой, поэтому сразу после create дубль может не определиться.

### Реальная проверка show, comments --since, pr-update (v0.7.2, issue #13)

Sandbox `Makscftg/card1000`, `GITHUB_DRY_RUN=0`, 2026-12-18. В issue #2 добавлены два тестовых
комментария ([старый](https://github.com/Makscftg/card1000/issues/2#issuecomment-7843575888),
[новый](https://github.com/Makscftg/card1000/issues/2#issuecomment-7843578951)), между ними — метка времени.
```text
$ python3 "$GH" --repo Makscftg/card1000 show 2
--- comment by Makscftg at 2026-12-18T14:36:01Z ---
smoke #13 old 1797604560
--- comment by Makscftg at 2026-12-18T14:36:07Z ---
smoke #13 new 1797604560
$ python3 "$GH" --repo Makscftg/card1000 comments 2 --since 2026-12-18T14:36:04Z
--- comment by Makscftg at 2026-12-18T14:36:07Z ---
smoke #13 new 1797604560
$ python3 "$GH" --repo Makscftg/card1000 pr-update 1 --body-file new.md   # тело: "pr-update smoke #13 1797604576"
{"html_url": "https://github.com/Makscftg/card1000/pull/1"}
# GET /repos/Makscftg/card1000/pulls/1 → body == "pr-update smoke #13 1797604576"
$ GITHUB_DRY_RUN=1 python3 "$GH" --repo Makscftg/card1000 pr-update 1 --body-file orig.md
[dry-run] PATCH /repos/Makscftg/card1000/pulls/1 ...
{"dry_run": true, "updated": false}
# GET → body не изменился; затем реальный pr-update с orig.md → исходное тело (425 символов) восстановлено
```
`created_at` выводится, фильтр строгий (старый комментарий отсечён), PATCH заменяет тело целиком,
dry-run ничего не меняет. Расхождений с моком `test_revision()` нет.

### Остальные проверки (v0.7.0, мок GitHub API)

Задача: issue #1 «add() returns wrong result» (`add` вычитает вместо сложения).

| Модель | Шаги агента | Ветка | PR | Комментарий | Токены / $ |
| --- | --- | --- | --- | --- | --- |
| claude-opus-5-5 | skill → show/prs → branch → правка → проверка → commit → push → pr → comment | `issue-1-add-returns-wrong-result` | ✓ (`Closes #1`, причина / изменения / проверка) | ✓ со ссылкой на PR | 124.6k / $0.30 |
| gpt-6.3-astra | skill → list → prs → show → branch → patch → проверка → commit → push → pr → comment | `issue-1-add-returns-wrong-result` | ✓ | ✓ со ссылкой на PR | 72.6k / $0.31 |

В коммите только `calc.py`. По итогам прогона с Claude исправлено:
- `branch` больше не блокируется неотслеживаемыми файлами;
- `clone_repo` добавляет служебные файлы ноутбука (`bridge_activity.log`, `opencode_output.txt`,
  `__pycache__/`) в `.git/info/exclude`.

Повторный прогон с astra после этого прошёл без лишних шагов.

Учёт токенов (v0.6.0), Responses API для astra (v0.5.0) и остальное не менялись. См.
[v0.6.0](../v0.6.0/README.md), [v0.4.0](../v0.4.0/README.md).

### Обновление github-issues

Источник истины — ячейка `GITHUB_SKILL_MD` / `GITHUB_SKILL_SCRIPT` ноутбука v0.7.2. Kaggle использует только ноутбук. После правок из корня репозитория обновите копии в `v0.7.2/skills/github-issues/` командой `python3 scripts/extract_skill.py` и запустите `python3 -m unittest discover -s tests`.

## GitHub Codespaces

`python3 $GH codespace create --repo owner/name --ref main` создаёт платную среду.
Затем `python3 $GH codespace status NAME` показывает состояние,
`python3 $GH codespace start NAME` ждёт Available до 5 минут.
После работы обязательно выполните `python3 $GH codespace stop NAME`.
NAME уникально для аккаунта. `GITHUB_DRY_RUN=1` выводит запросы без обращения к API.

### codespace exec

`python3 $GH codespace exec --repo owner/name NAME -- <команда>` выполняет команду внутри Codespace. REST GitHub не предоставляет такую операцию, поэтому используется файловый мост: в целевом репозитории устанавливаются файлы из `v0.7.2/codespace-exec/` (`devcontainer.json.template` → `.devcontainer/devcontainer.json`, `exec_handler.py` → `.devcontainer/exec_handler.py`). Обработчик запускается из `postCreateCommand`, читает запросы из ветки `codespace-exec` и публикует результат в `codespace-exec-result`. Клиент ждёт ответ `--timeout` секунд (по умолчанию 600), печатает stdout/stderr и возвращает код возврата команды. `GITHUB_DRY_RUN=1` показывает только планируемые запросы.

Владелец дал явное разрешение на автоматическое исполнение произвольных команд и полный доступ к окружению Codespace, включая риск сохранения вывода в истории Git.
