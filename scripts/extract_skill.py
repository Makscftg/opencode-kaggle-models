"""Export the embedded skill without running notebook code."""
import ast
import json
from pathlib import Path

VERSION = Path(__file__).resolve().parents[1] / 'v0.7.2'
FILES = {'GITHUB_SKILL_MD': 'SKILL.md', 'GITHUB_SKILL_SCRIPT': 'scripts/gh_issues.py'}


def main():
    notebook = VERSION / 'opencode-kaggle-models.v0.7.2.ipynb'
    for cell in json.loads(notebook.read_text(encoding='utf-8'))['cells']:
        source = ''.join(cell['source'])
        if cell['cell_type'] != 'code' or not all(name in source for name in FILES):
            continue
        values = {target.id: ast.literal_eval(node.value)
                  for node in ast.parse(source).body if isinstance(node, ast.Assign)
                  for target in node.targets if isinstance(target, ast.Name) and target.id in FILES}
        if values.keys() == FILES.keys():
            for name, filename in FILES.items():
                path = VERSION / 'skills/github-issues' / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(values[name].encode('utf-8'))
            return
    raise ValueError('Missing github-issues literals')


if __name__ == '__main__':
    main()
