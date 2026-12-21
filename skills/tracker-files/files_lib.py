"""Issue files as the tracker: `<home>/issues/<REPO>-<n>.md`, git-ignored. The first lines are `key:`, `title:`,
`status:`, `repo:` and optionally `project:`; the rest is the issue text."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), 'bin'))
from lib import atomic  # noqa: E402

STATES = ('TODO', 'IN_PROGRESS', 'IN_REVIEW', 'DONE', 'CANCELED')
FIELD = re.compile(r'^(key|title|status|repo|project):\s*(.*?)\s*$', re.M)


def folder(home):
    return os.path.join(home, 'issues')


def prefix(repo):
    return repo['id'].upper()


def read(path):
    fields = {}
    for name, value in FIELD.findall(open(path, encoding='utf-8').read()):
        fields.setdefault(name, value)
    return fields


def issues(ref, repo, home):
    """(rows, errors): every issue file of the repo, in the project `ref` (or every one for `*`)."""
    rows, errors = [], []
    for path in sorted(glob.glob(os.path.join(folder(home), f'{prefix(repo)}-*.md'))):
        fields = read(path)
        name = os.path.basename(path)[:-3]
        if fields.get('status', '').upper() not in STATES:
            errors.append(f'{name}: status must be one of {", ".join(STATES)}')
            continue
        if fields.get('repo') and fields['repo'] != repo['id']:
            errors.append(f'{name}: repo: {fields["repo"]} does not match the file name')
            continue
        if ref not in ('*', '') and fields.get('project') and fields['project'] != ref:
            continue
        rows.append({'key': fields.get('key') or name, 'title': fields.get('title', ''),
                     'state': fields['status'].upper(), 'url': 'file://' + path})
    return rows, errors


def describe(repo, home):
    return {'key_pattern': rf'{prefix(repo)}-\d+', 'issue_url': 'file://' + os.path.join(folder(home), '{key}.md')}


def set_status(key, wanted, repo, home):
    if wanted not in STATES:
        return {'ok': False, 'message': f'{wanted} is not one of {", ".join(STATES)}'}
    path = os.path.join(folder(home), f'{key}.md')
    if not key.startswith(prefix(repo) + '-') or not os.path.isfile(path):
        return {'ok': False, 'message': f'no issue file {key}.md for repo {repo["id"]}'}
    text = open(path, encoding='utf-8').read()
    old = (re.search(r'^status:\s*(\S+)', text, re.M) or [None, '?'])[1]
    text = re.sub(r'^status:.*$', f'status: {wanted}', text, count=1, flags=re.M) if re.search(r'^status:', text, re.M) \
        else f'status: {wanted}\n' + text
    atomic.write(path, text)
    return {'ok': True, 'message': f'{key}: {old} -> {wanted}', 'undo': f'set status: {old} in issues/{key}.md'}
