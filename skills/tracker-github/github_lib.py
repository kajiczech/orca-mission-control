"""GitHub Issues as the tracker. Status is a label; a closed issue is DONE, or CANCELED when closed as not planned."""
import json
import os
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(PLUGIN, 'bin'))
from lib import proc  # noqa: E402

ORDER = ('TODO', 'IN_PROGRESS', 'IN_REVIEW')
DEFAULT_LABELS = {'TODO': 'status: todo', 'IN_PROGRESS': 'status: in progress', 'IN_REVIEW': 'status: in review'}


def labels(settings):
    return {**DEFAULT_LABELS, **(settings.get('labels') or {})}


def state_of(issue, settings):
    if issue['state'] == 'CLOSED':
        return 'CANCELED' if issue.get('stateReason') == 'NOT_PLANNED' else 'DONE'
    names = {label['name'] for label in issue.get('labels') or []}
    found = [state for state in ORDER if labels(settings)[state] in names]
    return found[-1] if found else 'TODO'  # two status labels: the most advanced wins


def issues(ref, repo, settings, run=proc.run):
    cmd = ['gh', 'issue', 'list', '--repo', repo['github'], '--state', 'all', '--limit', '300',
           '--json', 'number,title,state,stateReason,labels,url']
    if ref and ref != '*':
        cmd += ['--label', ref]
    result = run(cmd, timeout=60)
    if result.returncode != 0:
        raise SystemExit(f'tracker-github: {(result.stderr or result.stdout).strip()[:300]}')
    return [{'key': f"#{i['number']}", 'title': i['title'], 'state': state_of(i, settings), 'url': i['url']}
            for i in json.loads(result.stdout or '[]')]


def describe(repo):
    return {'key_pattern': r'#\d+', 'issue_url': f"https://github.com/{repo['github']}/issues/{{key}}"}


def set_status(key, wanted, repo, settings, run=proc.run):
    number = key.lstrip('#')
    names = labels(settings)
    if wanted in ('DONE', 'CANCELED'):
        cmd = ['gh', 'issue', 'close', number, '--repo', repo['github'], '--reason',
               'completed' if wanted == 'DONE' else 'not planned']
        undo = f'gh issue reopen {number}'
    else:
        cmd = ['gh', 'issue', 'edit', number, '--repo', repo['github'], '--add-label', names[wanted]]
        for other in ORDER:
            if other != wanted:
                cmd += ['--remove-label', names[other]]
        undo = f'set the status label of #{number} back'
    result = run(cmd, timeout=60)
    return {'ok': result.returncode == 0, 'message': (result.stderr or result.stdout).strip()[:300] or f'#{number} -> {wanted}',
            'undo': undo}
