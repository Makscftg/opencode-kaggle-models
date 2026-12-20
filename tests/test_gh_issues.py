import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'v0.7.2/skills/github-issues/scripts/gh_issues.py'
GITHUB_SKILL_SCRIPT = SCRIPT.read_text(encoding='utf-8')


class SkillTests(unittest.TestCase):
    def test_codespaces(self):
        from unittest.mock import Mock, patch
        client = {'__name__': 'client'}
        exec(GITHUB_SKILL_SCRIPT, client)
        api = Mock(side_effect=[dict(name='demo', state=s) for s in
                   ('Queued', 'Shutdown', 'Starting', 'Available', 'Shutdown')])
        client.update(api=api, DRY=False)
        for args in ('create --repo Makscftg/card1000', 'status demo', 'start demo', 'stop demo'):
            with patch.object(sys, 'argv', ['cli', 'codespace', *args.split()]), patch('time.sleep'):
                client['main']()
        base = '/user/codespaces/demo'
        self.assertEqual([c.args[:2] for c in api.call_args_list], [
            ('POST', '/repos/Makscftg/card1000/codespaces'), ('GET', base),
            ('POST', base + '/start'), ('GET', base), ('POST', base + '/stop')])

    def test_codespace_exec_bridge(self):
        import base64
        import json
        import urllib.error
        from contextlib import redirect_stdout, redirect_stderr
        from unittest.mock import Mock, patch
        client = {'__name__': 'client'}
        exec(GITHUB_SKILL_SCRIPT, client)
        result = {'id': 'abc', 'stdout': 'ok\n', 'stderr': '', 'exit_code': 0}
        api = Mock(side_effect=[
            urllib.error.HTTPError('https://api.github.com', 404, 'Not Found', {}, None),
            {},
            {'content': base64.b64encode(json.dumps(result).encode()).decode()},
        ])
        client.update(api=api, DRY=False)
        with patch('uuid.uuid4') as uid, patch('time.sleep'):
            uid.return_value.hex = 'abc'
            with open('/dev/null', 'w') as out, open('/dev/null', 'w') as err:
                with patch.object(sys, 'argv', ['cli', 'codespace', 'exec',
                                  '--repo', 'Makscftg/card1000', 'demo',
                                  '--', 'echo', 'ok']), \
                     redirect_stdout(out), redirect_stderr(err):
                    code = client['main']()
        self.assertEqual(code, 0)
        self.assertEqual(api.call_args_list[1].args[0], 'PUT')
        self.assertIn('/contents/.codespace-exec/inbox.json', api.call_args_list[1].args[1])

    def test_cli(self):
        help_text = subprocess.check_output([sys.executable, SCRIPT, '--help'], text=True)
        self.assertRegex(help_text, r'\bcreate\b')
        self.assertRegex(help_text, r'\bcodespace\b')

    def test_revision(self):
        import io, json, sys, tempfile
        from contextlib import redirect_stdout
        from unittest.mock import Mock, patch
        client = {"__name__": "mock_client"}
        exec(GITHUB_SKILL_SCRIPT, client)
        branch = "issue-8-github-issues-create-issue"
        url = "https://github.com/Makscftg/card1000/pull/9"
        root = "/repos/Makscftg/card1000"
        old, new = "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
        issue = dict(number=8, state="open", title="test", user=dict(login="reviewer"), html_url="issue")
        rows = [dict(issue, created_at=old, body="previous"), dict(issue, created_at=new, body="отправлен на доработку")]
        pr = dict(issue, number=9, head=dict(ref=branch), base=dict(ref="main"), html_url=url)
        api = Mock(side_effect=[[pr], issue, rows, rows, pr, issue])
        git = Mock(side_effect=[branch, ""])
        client.update(api=api, git=git, DRY=False, _auth_env=lambda: {})

        def run(*args):
            out = io.StringIO()
            with patch.object(sys, "argv", ["gh_issues.py", "--repo", "Makscftg/card1000", *args]), redirect_stdout(out):
                client["main"]()
            return out.getvalue()

        assert branch in run("prs") and new in run("show", "8")
        fresh = run("comments", "8", "--since", old)
        assert "previous" not in fresh and "на доработку" in fresh
        run("push")
        assert git.call_count == 2 and git.call_args.args == ("push", "-u", "origin", branch)
        with tempfile.NamedTemporaryFile(mode="w") as body:
            body.write("Fixed. Closes #8")
            body.flush()
            assert json.loads(run("pr-update", "9", "--body-file", body.name))["html_url"] == url
        run("comment", "8", "--body", "Fixed: " + url)
        assert api.call_count == 6
        assert api.call_args_list[-2].args == ("PATCH", root + "/pulls/9", {"body": "Fixed. Closes #8"})
        assert api.call_args.args == ("POST", root + "/issues/8/comments", {"body": "Fixed: " + url})

    def test_create(self):
        import io, json, sys
        from contextlib import redirect_stdout
        from unittest.mock import patch
        client = {"__name__": "mock_client"}
        exec(GITHUB_SKILL_SCRIPT, client)
        calls = []

        def api(method, path, body=None, write=False, propagate=False):
            calls.append((method, path, body))
            if "/labels" in path:
                return [dict(name="bug")]
            return [] if method == "GET" else dict(number=5, html_url="https://x/5")
        client.update(DRY=False, token=lambda: "t", api=api)

        def run(*args):
            out = io.StringIO()
            with patch.object(sys, "argv", ["gh_issues.py", "--repo", "o/r", "create", "--body", "b", *args]), \
                    redirect_stdout(out):
                client["main"]()
            return json.loads(out.getvalue())

        res = run("--title", "no labels")
        assert res["ok"] and "warnings" not in res and "labels" not in calls[-1][2]
        assert not any("/labels" in c[1] for c in calls)
        res = run("--title", "with labels", "--priority", "p2", "--label", "bug")
        assert res["ok"] and res["labels"] == ["bug"] and calls[-1][2]["labels"] == ["bug"]
        assert "priority:p2" in res["warnings"][0]
