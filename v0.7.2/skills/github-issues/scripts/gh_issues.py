#!/usr/bin/env python3
"""Мини-клиент GitHub для агента: issues, ветки, push, pull request, комментарии.

Работает без gh CLI, только REST API. Токен берётся из GITHUB_TOKEN или из файла
$GH_ISSUES_AUTH_FILE (по умолчанию ~/.config/opencode/github_token) и никогда не печатается.
Репозиторий: --repo owner/name, $GITHUB_REPO или origin текущего git-репозитория.
GITHUB_DRY_RUN=1 — ничего не пишет в GitHub, только показывает, что было бы сделано.

Команды:
  create --title T --body-file F [--priority p2] [--label X] [--dry-run] [--allow-closed-duplicate]
  list [--state open] [--label L] [--limit 20]
  show N                         issue с комментариями
  branch N [--slug text]         git checkout -b issue-N-<slug> от свежей базовой ветки
  push                           git push -u origin <текущая ветка> (токен через заголовок)
  pr N --title T --body-file F   PR из текущей ветки в базовую, "Closes #N" добавляется сам
  comment N --body-file F        комментарий в issue
  prs [--state open]             список PR
  codespace create/status/start/stop/exec   управление Codespaces; exec — через файловый мост
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
DRY = os.environ.get("GITHUB_DRY_RUN", "").lower() in ("1", "true", "yes")


def die(msg: str, code: int = 1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def token() -> str:
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if not tok:
        path = Path(os.environ.get("GH_ISSUES_AUTH_FILE")
                    or Path.home() / ".config/opencode/github_token")
        if path.exists():
            tok = path.read_text().strip()
    return tok


def git(*args, check=True, env=None) -> str:
    p = subprocess.run(["git", *args], text=True, capture_output=True, env=env)
    if check and p.returncode != 0:
        die(f"git {' '.join(args)}: {(p.stderr or p.stdout).strip()[:500]}")
    return (p.stdout or "").strip()


def repo_slug(arg) -> str:
    slug = arg or os.environ.get("GITHUB_REPO", "")
    if not slug:
        url = git("remote", "get-url", "origin", check=False)
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
        slug = m.group(1) if m else ""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", slug or ""):
        die("не удалось определить репозиторий: укажите --repo owner/name или GITHUB_REPO")
    return slug


def api(method: str, path: str, body=None, write=False, propagate=False):
    if write and DRY:
        print(f"[dry-run] {method} {path}\n{json.dumps(body, ensure_ascii=False, indent=2)}")
        return {"dry_run": True}
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "opencode-kaggle-gh-issues")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    tok = token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    elif write:
        die("нет токена GitHub (GITHUB_TOKEN или файл токена) — запись невозможна")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if propagate:
            raise
        die(f"GitHub {e.code} на {method} {path}: {e.read().decode()[:500]}")


def default_branch(slug: str) -> str:
    return os.environ.get("GITHUB_BASE_BRANCH") or api("GET", f"/repos/{slug}")["default_branch"]


def read_body(a) -> str:
    if getattr(a, "body_file", None):
        return Path(a.body_file).read_text(encoding="utf-8")
    if getattr(a, "body", None):
        return a.body
    die("нужен --body-file (или --body)")


def create(a, slug):
    from difflib import SequenceMatcher
    def norm(t):
        return ' '.join(re.findall(r'\w+', t.casefold()))

    path = f'/repos/{slug}/issues'
    data = dict(title=a.title, body=read_body(a))
    labels = a.label + ([f'priority:{a.priority}'] if a.priority else [])
    if DRY or a.dry_run:
        return dict(ok=True, dry_run=True, action='POST ' + path, labels=labels)
    if not token():
        return dict(ok=False, skipped=True, error='Требуется токен с Issues: write')
    warnings = []
    if labels:
        # GitHub молча создаёт неизвестный лейбл (при push-доступе) или отвечает 422 — не отправляем такие.
        known, page = set(), 1
        while True:
            rows = api('GET', f'/repos/{slug}/labels?per_page=100&page={page}', propagate=True)
            known |= {l['name'] for l in rows}
            if len(rows) < 100:
                break
            page += 1
        missing = [l for l in labels if l not in known]
        labels = [l for l in labels if l in known]
        if missing:
            warnings.append(f"лейблы не найдены в {slug} и не добавлены: {', '.join(missing)}")
    if labels:
        data['labels'] = labels
    page, closed = 1, []
    while True:
        items = api('GET', f'{path}?state=all&per_page=100&page={page}', propagate=True)
        for item in items:
            if 'pull_request' not in item and SequenceMatcher(None, norm(a.title), norm(item['title'])).ratio() >= .9:
                if item.get('state') != 'closed':
                    return dict(ok=True, duplicate=True, number=item['number'], url=item['html_url'])
                closed.append(item['html_url'])
        if len(items) < 100:
            break
        page += 1
    if closed and not a.allow_closed_duplicate:
        return dict(ok=False, duplicate=True, state='closed', closed_duplicates=closed,
                    error='Есть закрытые issue с похожим заголовком; новая не создана. '
                          'Создать всё равно: --allow-closed-duplicate')
    item = api('POST', path, data, write=True, propagate=True)
    result = dict(ok=True, number=item['number'], url=item['html_url'], labels=labels)
    if closed:
        result['closed_duplicates'] = closed
    if warnings:
        result['warnings'] = warnings
    return result


def cmd_create(a, slug):
    try:
        result = create(a, slug)
    except urllib.error.HTTPError as exc:
        msg = f'GitHub HTTP {exc.code}'
        if exc.code in (401, 403, 404):
            msg += ': проверьте доступ и Issues: write'
        elif exc.code == 422:
            msg += ': GitHub отклонил данные (заголовок/лейблы) — проверьте их и повторите без --label/--priority'
        result = dict(ok=False, skipped=True, error=msg)
    except OSError:
        result = dict(ok=False, error='Проверьте файл описания и соединение с GitHub')
    print(json.dumps(result, ensure_ascii=False))


def cmd_list(a, slug):
    q = f"?state={a.state}&per_page={a.limit}" + (f"&labels={a.label}" if a.label else "")
    items = [i for i in api("GET", f"/repos/{slug}/issues{q}") if "pull_request" not in i]
    if not items:
        print("issues нет")
    for i in items:
        labels = ",".join(l["name"] for l in i.get("labels", []))
        print(f"#{i['number']} [{i['state']}] {i['title']}"
              + (f"  ({labels})" if labels else "") + f"  comments={i.get('comments', 0)}")


def cmd_show(a, slug):
    i = api("GET", f"/repos/{slug}/issues/{a.number}")
    print(f"#{i['number']} [{i['state']}] {i['title']}\nauthor: {i['user']['login']}\n"
          f"url: {i['html_url']}\n\n{i.get('body') or '(без описания)'}")
    cmd_comments(a, slug)


def timestamp(value):
    from datetime import datetime
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("ISO timestamp requires timezone")
    return dt


def cmd_comments(a, slug):
    since = getattr(a, "since", None)
    page = 1
    while True:
        rows = api("GET", f"/repos/{slug}/issues/{a.number}/comments?per_page=100&page={page}")
        for c in rows:
            date = c["created_at"]
            if since is None or timestamp(date) > since:
                print(f"\n--- comment by {c['user']['login']} at {date} ---\n{c['body']}")
        if len(rows) < 100:
            return
        page += 1


def cmd_update(a, slug):
    pr = api("PATCH", f"/repos/{slug}/pulls/{a.number}", {"body": read_body(a)}, write=True)
    if pr.get("dry_run"):
        print(json.dumps({"dry_run": True, "updated": False}))
        return
    print(json.dumps({"html_url": pr["html_url"]}))


def cmd_branch(a, slug):
    # Неотслеживаемые файлы (логи, __pycache__) переходу не мешают — проверяем только tracked.
    if git("status", "--porcelain", "--untracked-files=no"):
        die("в рабочей копии есть незакоммиченные изменения — закоммитьте или уберите их")
    base = default_branch(slug)
    git("fetch", "origin", base, check=False)
    title = a.slug or api("GET", f"/repos/{slug}/issues/{a.number}")["title"]
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "fix"
    name = f"issue-{a.number}-{s}"
    start = f"origin/{base}" if git("rev-parse", "--verify", f"origin/{base}",
                                    check=False) else base
    git("checkout", "-B", name, start)
    print(f"branch: {name} (от {start})")


def _auth_env():
    tok = token()
    env = os.environ.copy()
    if tok:
        basic = base64.b64encode(f"x-access-token:{tok}".encode()).decode()
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.extraheader",
                   GIT_CONFIG_VALUE_0=f"Authorization: Basic {basic}")
    return env


def cmd_push(a, slug):
    br = git("rev-parse", "--abbrev-ref", "HEAD")
    if br in ("main", "master", "HEAD"):
        die(f"push из ветки {br} запрещён — сначала `branch N`")
    if DRY:
        print(f"[dry-run] git push -u origin {br}")
        return
    git("push", "-u", "origin", br, env=_auth_env())
    print(f"pushed: {br}")


def cmd_pr(a, slug):
    br = git("rev-parse", "--abbrev-ref", "HEAD")
    if not br.startswith("issue-"):
        die(f"текущая ветка {br} не похожа на ветку задачи (issue-N-...)")
    body = read_body(a)
    if f"#{a.number}" not in body:
        body += f"\n\nCloses #{a.number}"
    owner = slug.split("/")[0]
    pr = api("POST", f"/repos/{slug}/pulls",
             {"title": a.title, "head": f"{owner}:{br}", "base": default_branch(slug),
              "body": body, "draft": a.draft}, write=True)
    print("[dry-run] PR не создан" if pr.get("dry_run") else f"PR: {pr.get('html_url')}")


def cmd_comment(a, slug):
    c = api("POST", f"/repos/{slug}/issues/{a.number}/comments",
            {"body": read_body(a)}, write=True)
    print("[dry-run] комментарий не отправлен" if c.get("dry_run")
          else f"comment: {c.get('html_url')}")


def cmd_prs(a, slug):
    for p in api("GET", f"/repos/{slug}/pulls?state={a.state}&per_page=50"):
        print(f"PR #{p['number']} [{p['state']}] {p['head']['ref']} -> {p['base']['ref']}: "
              f"{p['title']}  {p['html_url']}")


def cmd_codespace(a, slug):
    import time
    action = a.action
    body = None
    if action == 'create':
        path = f'/repos/{slug}/codespaces'
        body = {'ref': a.ref}
    else:
        if not a.name.replace('-', '').isalnum():
            die('Некорректное имя Codespace')
        base = '/user/codespaces/' + a.name
        path = base if action == 'status' else base + '/' + action
    write = action != 'status'
    method = 'POST' if write else 'GET'
    if DRY:
        print('[dry-run]', method, path, body or '')
        return
    result = api(method, path, body, write=write)
    if action == 'start':
        deadline = time.monotonic() + 300
        while result.get('state') != 'Available':
            if result.get('state') in ('Failed', 'Deleted', 'Unavailable') or time.monotonic() >= deadline:
                die(f'{a.name}: запуск не завершён ({result.get("state")})')
            time.sleep(5)
            result = api('GET', base)
    print(result['name'], result['state'])


def _contents_path(slug: str, path: str, branch: str) -> str:
    return f'/repos/{slug}/contents/{path}?ref={branch}'


def _get_contents_meta(slug: str, path: str, branch: str):
    target = _contents_path(slug, path, branch)
    try:
        return api('GET', target, propagate=True)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _put_contents(slug: str, path: str, branch: str, obj: dict, message: str):
    meta = _get_contents_meta(slug, path, branch)
    body = {
        'message': message,
        'branch': branch,
        'content': base64.b64encode(
            json.dumps(obj, ensure_ascii=False).encode()).decode(),
    }
    if meta and meta.get('sha'):
        body['sha'] = meta['sha']
    return api('PUT', f'/repos/{slug}/contents/{path}', body, write=True)


def _read_contents_json(slug: str, path: str, branch: str):
    meta = _get_contents_meta(slug, path, branch)
    if not meta or 'content' not in meta:
        return None
    return json.loads(base64.b64decode(meta['content']))


def cmd_codespace_exec(a, slug: str):
    """Отправить команду в запущенный Codespace через файловый мост.

    В целевом репозитории должен быть установлен обработчик из
    v0.7.2/codespace-exec/ (devcontainer.json + exec_handler.py).
    """
    import time
    import uuid
    cmd = list(a.command)
    if cmd and cmd[0] == '--':
        cmd = cmd[1:]
    if not cmd:
        die('codespace exec: пустая команда')
    cmd_text = ' '.join(cmd)
    request_id = uuid.uuid4().hex
    inbox = '.codespace-exec/inbox.json'
    outbox = '.codespace-exec/outbox.json'
    in_branch = 'codespace-exec'
    out_branch = 'codespace-exec-result'
    if DRY:
        print(f'[dry-run] PUT {inbox}@{in_branch}: {request_id} {cmd_text}')
        print(f'[dry-run] GET {outbox}@{out_branch} до появления id {request_id}')
        return 0
    _put_contents(slug, inbox, in_branch,
                  {'id': request_id, 'cmd': cmd_text, 'name': a.name},
                  f'codespace exec {request_id}')
    deadline = time.monotonic() + a.timeout
    while time.monotonic() < deadline:
        result = _read_contents_json(slug, outbox, out_branch)
        if result and result.get('id') == request_id:
            sys.stdout.write(result.get('stdout') or '')
            sys.stderr.write(result.get('stderr') or '')
            return int(result.get('exit_code', 1))
        time.sleep(3)
    die(f'codespace exec {request_id}: результат не получен за {a.timeout} с — '
        f'проверьте, что обработчик запущен в Codespace')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--state", default="open")
    s.add_argument("--label"); s.add_argument("--limit", type=int, default=20)
    s = sub.add_parser("show"); s.add_argument("number", type=int)
    s = sub.add_parser("comments"); s.add_argument("number", type=int)
    s.add_argument("--since", type=timestamp)
    s = sub.add_parser("pr-update"); s.add_argument("number", type=int)
    s.add_argument("--body-file", required=True)
    s = sub.add_parser("branch"); s.add_argument("number", type=int); s.add_argument("--slug")
    sub.add_parser("push")
    s = sub.add_parser("pr"); s.add_argument("number", type=int)
    s.add_argument("--title", required=True); s.add_argument("--body-file")
    s.add_argument("--body"); s.add_argument("--draft", action="store_true")
    s = sub.add_parser("comment"); s.add_argument("number", type=int)
    s.add_argument("--body-file"); s.add_argument("--body")
    s = sub.add_parser("prs"); s.add_argument("--state", default="open")
    s = sub.add_parser('create')
    s.add_argument('--title', required=True)
    body = s.add_mutually_exclusive_group(required=True)
    body.add_argument('--body-file')
    body.add_argument('--body')
    s.add_argument('--priority')
    s.add_argument('--label', action='append', default=[])
    s.add_argument('--dry-run', action='store_true')
    s.add_argument('--allow-closed-duplicate', action='store_true')
    cs = sub.add_parser('codespace', help='create/status/start/stop/exec')
    actions = cs.add_subparsers(dest='action', required=True)
    for action in ('create', 'status', 'start', 'stop'):
        parser = actions.add_parser(action)
        parser.add_argument('--repo', default=argparse.SUPPRESS)
        if action == 'create':
            parser.add_argument('--ref', default='main')
        else:
            parser.add_argument('name')
    ex = actions.add_parser('exec', help='выполнить команду через файловый мост')
    ex.add_argument('--repo', default=argparse.SUPPRESS)
    ex.add_argument('name')
    ex.add_argument('--timeout', type=int, default=600)
    ex.add_argument('command', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.cmd == 'codespace':
        if a.action in ('create', 'exec') and not a.repo:
            ap.error(f'codespace {a.action} требует --repo')
        if a.action == 'exec':
            return cmd_codespace_exec(a, a.repo)
        return cmd_codespace(a, a.repo)
    slug = repo_slug(a.repo)
    {"create": cmd_create, "comments": cmd_comments, "pr-update": cmd_update, "list": cmd_list, "show": cmd_show, "branch": cmd_branch, "push": cmd_push,
     "pr": cmd_pr, "comment": cmd_comment, "prs": cmd_prs}[a.cmd](a, slug)


if __name__ == "__main__":
    main()
