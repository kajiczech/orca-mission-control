"""Linear as the tracker: issues of a project, issue status, the key pattern. Reads go through bin/linear-gql."""
import json
import os
import re
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(PLUGIN, 'bin'))
from lib import proc  # noqa: E402

BY_TYPE = {'backlog': 'BACKLOG', 'triage': 'BACKLOG', 'unstarted': 'TODO', 'started': 'IN_PROGRESS',
           'completed': 'DONE', 'canceled': 'CANCELED', 'duplicate': 'CANCELED'}


def state_of(state, settings):
    """A Linear state ({name, type}) as the contract enum: settings.states by name first, else by type."""
    mapped = (settings.get('states') or {}).get(state['name'])
    if mapped:
        return mapped
    if state['type'] == 'started' and re.search(r'review', state['name'], re.I):
        return 'IN_REVIEW'
    return BY_TYPE.get(state['type'], 'BACKLOG')  # an unknown type must never start work


def project_filter(ref):
    """A project URL (…/project/<slug>-<id>) filters by slug id; anything else by name."""
    found = re.search(r'/project/(?:[\w-]*-)?([0-9a-f]{8,})/?$', ref)
    return {'slugId': {'eq': found.group(1)}} if found else {'name': {'eq': ref}}


def gql(query, variables):
    result = proc.run([sys.executable, os.path.join(PLUGIN, 'bin', 'linear-gql'), query, json.dumps(variables)], timeout=60)
    if result.returncode != 0:
        raise SystemExit(f'tracker-linear: {(result.stderr or result.stdout).strip()[:300]}')
    data = json.loads(result.stdout)
    if data.get('errors'):
        raise SystemExit(f"tracker-linear: {data['errors'][0].get('message')}")
    return data['data']


ISSUES = '''query($f: IssueFilter!, $after: String) { issues(filter: $f, first: 100, after: $after) {
  nodes { identifier title url state { name type } } pageInfo { hasNextPage endCursor } } }'''


def issues(ref, settings, read=gql):
    rows, after = [], None
    while True:
        page = read(ISSUES, {'f': {'project': project_filter(ref)}, 'after': after})['issues']
        rows += [{'key': n['identifier'], 'title': n['title'], 'state': state_of(n['state'], settings), 'url': n['url']}
                 for n in page['nodes']]
        if not page['pageInfo']['hasNextPage']:
            return rows
        after = page['pageInfo']['endCursor']


def describe(settings):
    team = settings.get('team')
    workspace = settings.get('workspace')
    return {'key_pattern': rf'{re.escape(team)}-\d+' if team else r'[A-Z][A-Z0-9]*-\d+',
            'issue_url': f'https://linear.app/{workspace}/issue/{{key}}' if workspace else 'https://linear.app/issue/{key}'}


STATES = '''query($key: String!) { issue(id: $key) { id team { states { nodes { id name type } } } } }'''
UPDATE = '''mutation($id: String!, $state: String!) { issueUpdate(id: $id, input: { stateId: $state }) { success } }'''


def target_state(states, wanted, settings):
    """The team state for a contract enum: settings.states first, else the first state of the matching type."""
    for state in states:
        if (settings.get('states') or {}).get(state['name']) == wanted:
            return state
    matching = [s for s in states if state_of(s, settings) == wanted]
    matching.sort(key=lambda s: s['type'] == 'triage')  # triage is an inbox: use it only when there is no backlog
    return matching[0] if matching else None


def set_status(key, wanted, settings, read=gql):
    issue = read(STATES, {'key': key})['issue']
    state = target_state(issue['team']['states']['nodes'], wanted, settings)
    if not state:
        return {'ok': False, 'message': f'no Linear state maps to {wanted}; set [areas.tracker.settings] states'}
    ok = read(UPDATE, {'id': issue['id'], 'state': state['id']})['issueUpdate']['success']
    return {'ok': ok, 'message': f'{key} -> {state["name"]}', 'undo': f'set {key} back to its old state in Linear'}
