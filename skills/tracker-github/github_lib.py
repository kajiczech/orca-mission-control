"""GitHub Issues as the tracker. Status is a label; an open issue without one is in the BACKLOG. A closed issue is DONE,
or CANCELED when closed as not planned."""
import json
import os
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(PLUGIN, 'bin'))
from lib import proc  # noqa: E402

LIMIT = 1000
ORDER = ('TODO', 'IN_PROGRESS', 'IN_REVIEW')
DEFAULT_LABELS = {'TODO': 'status: todo', 'IN_PROGRESS': 'status: in progress', 'IN_REVIEW': 'status: in review'}


def labels(settings):
    return {**DEFAULT_LABELS, **(settings.get('labels') or {})}


def state_of(issue, settings):
    if issue['state'] == 'CLOSED':
        return 'CANCELED' if issue.get('stateReason') == 'NOT_PLANNED' else 'DONE'
    names = {label['name'] for label in issue.get('labels') or []}
    found = [state for state in ORDER if labels(settings)[state] in names]
    return found[-1] if found else 'BACKLOG'  # two status labels: the most advanced wins


def issues(ref, repo, settings, run=proc.run):
    cmd = ['gh', 'issue', 'list', '--repo', repo['github'], '--state', 'all', '--limit', str(LIMIT),
           '--json', 'number,title,state,stateReason,labels,url']
    if ref and ref != '*':
        cmd += ['--label', ref]
    result = run(cmd, timeout=60)
    if result.returncode != 0:
        raise SystemExit(f'tracker-github: {(result.stderr or result.stdout).strip()[:300]}')
    rows = json.loads(result.stdout or '[]')
    if len(rows) >= LIMIT:
        raise SystemExit(f'tracker-github: {LIMIT} or more issues match: set tracker_project to a label that marks fewer')
    return [{'key': f"#{i['number']}", 'title': i['title'], 'state': state_of(i, settings), 'url': i['url']} for i in rows]


def describe(repo):
    return {'key_pattern': r'#\d+', 'issue_url': f"https://github.com/{repo['github']}/issues/{{key}}"}


def set_status(key, wanted, repo, settings, run=proc.run):
    number = key.lstrip('#')

    def issue(command, *args):
        return run(['gh', 'issue', command, number, '--repo', repo['github'], *args], timeout=60)

    def answer(result, undo=''):
        return {'ok': result.returncode == 0, 'undo': undo,
                'message': (result.stderr or result.stdout).strip()[:300] or f'#{number} -> {wanted}'}

    if wanted in ('DONE', 'CANCELED'):
        return answer(issue('close', '--reason', 'completed' if wanted == 'DONE' else 'not planned'),
                      f'gh issue reopen {number}')
    now = issue('view', '--json', 'state')
    if now.returncode != 0:
        return answer(now)
    if json.loads(now.stdout)['state'] == 'CLOSED':
        reopened = issue('reopen')
        if reopened.returncode != 0:
            return answer(reopened)
    changes = []
    for state in ORDER:
        changes += ['--add-label' if state == wanted else '--remove-label', labels(settings)[state]]
    return answer(issue('edit', *changes), f'set the status of #{number} back')
