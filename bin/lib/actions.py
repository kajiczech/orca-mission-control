"""actions.jsonl in the home: one line per outside write that ran, with a hint how to undo it by hand."""
import json
import os
import time

from lib import config


def path(home=None):
    return os.path.join(home or config.HOME, 'actions.jsonl')


def undo_hint(argv, kind):
    args = list(argv)
    if args[:3] == ['gh', 'pr', 'merge']:
        return f'revert PR #{args[3]}' if len(args) > 3 else 'revert the PR'
    if args[:3] == ['gh', 'pr', 'edit'] and kind == 'label':
        return ' '.join(a.replace('--add-label', '--remove-label') if a.startswith('--add-label') else
                        a.replace('--remove-label', '--add-label') if a.startswith('--remove-label') else a for a in args)
    if args[:2] == ['git', 'push'] or (args[:1] == ['git'] and 'push' in args):
        return 'force-push the previous SHA by hand (git reflog shows it)'
    if kind == 'tracker':
        return 'set it back to the old status by hand in the tracker'
    if kind == 'approval':
        return 'review or dismiss the decision on GitHub'
    if kind == 'release':
        return 'check the workflow or release on GitHub and roll back if needed'
    if kind == 'merge':
        return 'a release or re-run cannot be undone here: roll back from the Releases tab'
    return 'undo it by hand on GitHub'


def append(kind, argv, cwd, item, undo, home=None, exit_code=0):
    row = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'kind': kind, 'argv': list(argv), 'cwd': cwd, 'item': item,
           'undo': undo, 'exit': exit_code}
    with open(path(home), 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def last(n=50, home=None):
    """The newest n readable lines, newest first, and the number of unreadable lines: (rows, bad)."""
    rows, bad = [], 0
    try:
        lines = open(path(home), encoding='utf-8').read().splitlines()
    except FileNotFoundError:
        return [], 0
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            bad += 1
    return rows[::-1][:n], bad
