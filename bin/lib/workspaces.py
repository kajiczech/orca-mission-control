"""Item -> Orca workspace path, and one record shape per Orca worker."""
import os
import re
import time


def orca_rows(worktrees):
    """(path, branch) per Orca worktree, from `orca worktree list`."""
    return [(row.get('path') or '', (row.get('branch') or '').removeprefix('refs/heads/')) for row in worktrees]


def workspace_path(text, rows):
    """The Orca workspace of a board cell: by branch name, else by a workspace path inside the cell."""
    for path, branch in sorted(rows, key=lambda row: -len(row[1])):
        if branch and re.search(r'(?<![\w/-])' + re.escape(branch) + r'(?![\w/-])', text):
            return path
    for path, _ in sorted(rows, key=lambda row: -len(row[0])):
        if path and path in text:
            return path
    return None


def branch_of(path, rows):
    return next((branch for p, branch in rows if p == path), None) if path else None


def inside(path, folder):
    return bool(path and folder) and (path == folder or path.startswith(folder.rstrip('/') + '/'))


def worker_record(worker, tasks, run):
    """The fields every script reads from one `worker-list` row."""
    resource = worker.get('resource') or {}
    projection = worker.get('projection') or {}
    task = tasks.get(worker.get('taskId'), {})
    tree = resource.get('worktreeId') or ''
    return {
        'id': worker['dispatchId'], 'run': run, 'task': worker.get('taskId'),
        'title': task.get('task_title') or task.get('display_name') or task.get('title') or '?',
        'workspace': tree.split('/')[-1],
        'path': tree.split('::', 1)[-1] or None,
        'live': (projection.get('liveness') or {}).get('verdict'),
        'tab': worker.get('agentTerminalHandle'),
        'status': worker.get('dispatchStatus'),
        'release': resource.get('releaseState'),
        'owned': resource.get('ownershipState') == 'owned',
        'session': (resource.get('endpointIncarnation') or '').partition('structured:')[2] or None,
        'retained': 'retained' in (resource.get('releaseState'), worker.get('terminalState')),
        # A kept item agent finished its first dispatch but stays on its item (it waits for CI, the owner, the next
        # step): it counts as the item's agent, not as idle.
        'idle': worker.get('dispatchStatus') == 'completed' and not (
            'retained' in (resource.get('releaseState'), worker.get('terminalState'))
            and (projection.get('liveness') or {}).get('verdict') == 'live'),
        'attention': sorted((projection.get('attention') or {}).get('categories') or []),
    }


def running(record):
    """A live agent that still works: its dispatch is not settled."""
    return record['live'] == 'live' and not settled(record)


def settled(record):
    return record['status'] in ('completed', 'failed', 'stopped')


def open_workers(records, path, sessions, terminals):
    """[(worker, its open Orca session)] for the workers Mission Control may close, in the given order.
    Match on the session or pane: Orca can report an open, waiting chat as exited."""
    panes = {t.get('handle'): f"{t.get('tabId')}:{t.get('leafId')}" for t in terminals}
    by_id = {s.get('orcaSessionId'): s for s in sessions if s.get('orcaSessionId')}
    by_pane = {s.get('paneKey'): s for s in sessions if s.get('paneKey')}
    found = [(w, by_id.get(w['session']) or by_pane.get(panes.get(w['tab']))) for w in records
             if w['owned'] and inside(w['path'], path)]
    return [(w, session) for w, session in found if session]


def dashboard_workers(by_project, connected):
    """Show one agent per handle across runs and projects. Keep dispatch history for automation."""
    by_tab = {}
    for project, records in by_project.items():
        for w in records:
            tab = w['tab']
            if not tab or not w['status'] or (w['path'] and not os.path.isdir(w['path'])):
                continue
            # A completed, retained terminal can lose its liveness signal while waiting at the prompt.
            if w['live'] == 'live':
                if not running(w) and not (w['status'] == 'completed' and w['retained']):
                    continue
            elif not (w['live'] == 'unverifiable' and w['retained'] and w['idle'] and tab in connected):
                continue
            # Orca returns newest first. A live assignment beats an older retained record on the same tab.
            if tab not in by_tab or (by_tab[tab][1]['idle'] and not w['idle']):
                by_tab[tab] = project, w
    visible = {project: [] for project in by_project}
    for project, record in by_tab.values():
        visible[project].append(record)
    return visible


def match_dashboard_agents(projects, sessions):
    """Match only a unique item in the exact workspace. Leave orchestration's own run records untouched."""
    owners = {}
    for project in projects:
        for item in project['items']:
            if item.get('_path') and item.get('Item') and item['_phase']['phase'] != 'DONE':
                owners.setdefault(item['_path'], []).append((project, item))

    def owner(path, title):
        matches = [(p, it) for p, it in owners.get(path, [])
                   if (title or '').casefold().startswith(it['Item'].casefold() + ':')]
        return matches[0] if len(matches) == 1 else (None, None)

    # A worker can be launched under the coordinator's current run instead of its item's run.
    workers = [(p, w) for p in projects for w in p['workers']]
    for project in projects:
        project['workers'] = []
    for project, worker in workers:
        path, title = worker.get('path'), worker.get('title') or ''
        target, item = owner(path, title)
        if not item:
            # A worker may have a generic title. Never guess across shared workspaces.
            candidates = owners.get(path, []) if path else [
                (project, it) for it in project['items'] if it.get('Item')
                and it['_phase']['phase'] != 'DONE'
                and title.casefold().startswith(it['Item'].casefold() + ':')]
            if len(candidates) == 1 and (':' not in title or not path):
                target, item = candidates[0]
        worker['item'] = item['Item'] if item else None
        (target or project)['workers'].append(worker)
    for project in projects:
        project['workers'].sort(key=lambda w: bool(w.get('idle')))

    # Keep conversation contents out of the dashboard and its saved snapshot.
    for session in sessions:
        if session.get('hostId', 'local') != 'local':
            continue
        path = (session.get('worktreeId') or '').split('::', 1)[-1]
        for _, item in owners.get(path, []):
            item['_open_chat'] = True  # whoever started it, the owner can talk to it
        _, item = owner(path, session.get('title'))
        at = session.get('updatedAt')
        if item and isinstance(at, (int, float)) and item.get('_session', {}).get('at', 0) < at <= time.time() * 1000:
            latest = (item.get('_latest') or {}).get('at', '')
            stamp = time.strftime('%Y-%m-%d %H:%M', time.localtime(at / 1000))
            item['_session'] = {'at': at, 'state': session.get('state'), 'newer': stamp > latest}
