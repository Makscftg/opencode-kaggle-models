#!/usr/bin/env python3
"""Файловый мост для `gh_issues.py codespace exec`.

Устанавливается в целевом репозитории как `.devcontainer/exec_handler.py`
и запускается в фоне из `postCreateCommand`. Читает команды из ветки
`codespace-exec`, выполняет их и публикует результат в ветке
`codespace-exec-result`. Токен не читает и не печатает: push идёт через
стандартные git-учётные данные Codespace.
"""
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path

IN_BRANCH = 'codespace-exec'
OUT_BRANCH = 'codespace-exec-result'
IN_FILE = '.codespace-exec/inbox.json'
OUT_FILE = '.codespace-exec/outbox.json'
POLL = 3


def git(repo, *args, check=True):
    p = subprocess.run(['git', '-C', str(repo), *args],
                       capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f'git {" ".join(args)}: {(p.stderr or p.stdout)[:400]}')
    return (p.stdout or '').strip()


def find_repo():
    base = Path('/workspaces')
    for p in base.iterdir() if base.exists() else []:
        if (p / '.git').exists():
            return p
    raise RuntimeError('репозиторий не найден в /workspaces')


def ensure_branches(repo):
    git(repo, 'config', 'user.email', 'codespace-exec@local')
    git(repo, 'config', 'user.name', 'codespace-exec')
    git(repo, 'fetch', 'origin', check=False)
    git(repo, 'branch', OUT_BRANCH, 'main', check=False)
    git(repo, 'push', '-u', 'origin', OUT_BRANCH, check=False)
    git(repo, 'fetch', 'origin', IN_BRANCH, check=False)


def read_command(repo):
    git(repo, 'fetch', 'origin', IN_BRANCH, check=False)
    raw = git(repo, 'show', f'origin/{IN_BRANCH}:{IN_FILE}', check=False)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def publish_result(repo, result):
    tmp = Path(tempfile.mkdtemp(prefix='codespace-exec-'))
    git(repo, 'clone', '--quiet', '--branch', OUT_BRANCH, '--single-branch',
        str(repo), str(tmp / 'out'), check=False)
    out = tmp / 'out'
    if not (out / '.git').exists():
        # ветка ещё не создана на сервере — создаём из main
        git(repo, 'clone', '--quiet', str(repo), str(out))
        git(out, 'checkout', '-B', OUT_BRANCH)
    path = out / OUT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
    git(out, 'add', OUT_FILE)
    git(out, 'commit', '-m', f'exec result {result["id"]}', check=False)
    git(out, 'push', '-f', 'origin', OUT_BRANCH, check=False)


def main():
    repo = find_repo()
    ensure_branches(repo)
    seen = None
    while True:
        req = read_command(repo)
        if req and req.get('id') and req['id'] != seen:
            seen = req['id']
            try:
                p = subprocess.run(req.get('cmd', ''), shell=True,
                                   cwd=str(repo), capture_output=True,
                                   text=True, timeout=3600)
                result = {'id': seen, 'stdout': p.stdout, 'stderr': p.stderr,
                          'exit_code': p.returncode}
            except subprocess.TimeoutExpired as e:
                result = {'id': seen, 'stdout': e.stdout or '',
                          'stderr': (e.stderr or '') + '\nTIMEOUT',
                          'exit_code': 124}
            publish_result(repo, result)
        time.sleep(POLL)


if __name__ == '__main__':
    main()
