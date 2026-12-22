"""Ignore entries for the home folder: written first, checked with `git check-ignore`. A home inside a git repo gets
the entries in that repo's .git/info/exclude, so no shared file changes; any other home gets its own .gitignore."""
import os

from lib import proc

ENTRIES = ('config.toml', 'setup-draft.toml', 'PLAYBOOK.md', 'local/', 'issues/', 'projects/', 'actions.jsonl',
           'shim.log', 'shim.log.1', 'bin', '.cache/', '.dispatcher-terminal', '.dashboard-terminal', '.watchdog-terminal', '.wait-event.lock', '*.json', '*.tmp')
CHECKED = ('config.toml', 'setup-draft.toml', 'PLAYBOOK.md', 'local/x.md', 'issues/SHOP-1.md', 'projects/', 'actions.jsonl')
MARK = '# Mission Control home: personal files'


def _git(path, *args):
    result = proc.run(['git', '-C', path, *args], timeout=30)
    return result.stdout.strip() if result.returncode == 0 else None


def _append(path, lines):
    old = open(path, encoding='utf-8').read() if os.path.isfile(path) else ''
    missing = [line for line in lines if line not in old.splitlines()]
    if missing:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(('' if not old or old.endswith('\n') else '\n') + '\n'.join([MARK, *missing]) + '\n')


def ensure(home):
    """Create the home and its ignore entries. Returns the problems (empty when every entry is confirmed)."""
    home = os.path.realpath(os.path.expanduser(home))
    os.makedirs(home, exist_ok=True)
    top = _git(home, 'rev-parse', '--show-toplevel')
    if not top:
        _append(os.path.join(home, '.gitignore'), ENTRIES)
        return []
    top = os.path.realpath(top)
    prefix = os.path.relpath(home, top)
    common = _git(home, 'rev-parse', '--git-common-dir')
    exclude = os.path.join(common if os.path.isabs(common) else os.path.join(home, common), 'info', 'exclude')
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    _append(exclude, ['/' + os.path.join(prefix, e) if prefix != '.' else '/' + e for e in ENTRIES])
    problems = []
    for name in CHECKED:
        if proc.run(['git', '-C', home, 'check-ignore', '-q', '--no-index', name], timeout=30).returncode != 0:
            problems.append(f'{name} is not ignored by the repo at {top}')
    return problems
