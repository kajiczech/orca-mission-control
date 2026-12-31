"""The dashboard data (/api): boards, Orca workers, PRs and releases, Linear, services, and the Needs-you list."""
import dataclasses
import glob
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from lib import (actions, areas, atomic, config, cost, doctor, gh, machine, needs, orca, phases, proc, projects, quick, reviews,
                 selfcheck, shipping, snapshot, usage, workspaces)


def tracker_issues(project, errors):
    """The project's issues from the tracker area ({key, title, state, url}), open ones first. None when the project
    has no `tracker_project:` or the tracker is unavailable (then errors gets `tracker:<project>`)."""
    ref = project.workflow.get('tracker_project')
    if not ref:
        return None
    try:
        rows = areas.call('tracker', 'issues', ref, repo_id=project.repo_id)
    except areas.AreaUnavailable as error:
        errors[f'tracker:{project.id}'] = str(error)
        return None
    return sorted(rows or [], key=lambda n: n['state'] in ('DONE', 'CANCELED'))


_DESCRIBE = {}


def tracker_describe(repo_id, errors):
    """{key_pattern, issue_url} of the repo's tracker, read once per run of the process."""
    if repo_id not in _DESCRIBE:
        try:
            _DESCRIBE[repo_id] = areas.call('tracker', 'describe', repo_id=repo_id) or {}
        except areas.AreaUnavailable as error:
            errors[f'tracker-describe:{repo_id}'] = str(error)
            return {}
    return _DESCRIBE[repo_id]


# --- items -----------------------------------------------------------------------------------------------------

IMAGE = ('.png', '.jpg', '.jpeg', '.gif', '.webp')


def _images(where, shots):
    return sorted(os.path.relpath(f, shots) for f in glob.glob(f'{where}/*') if f.lower().endswith(IMAGE))


def add_files(project, item):
    """Plans, screenshots (newest run with images), gates, the human-test page and the review details."""
    name = item.get('Item', '')
    item['_plans'] = sorted((os.path.basename(f) for f in glob.glob(f'{project.folder}/plans/{name}-*.md')),
                            key=lambda f: ('review' in f, f))
    shots = f'{project.folder}/screenshots/{name}'
    runs = sorted(d for d in glob.glob(f'{shots}/run-*') if os.path.isdir(d))
    item['_shot_runs'] = [os.path.basename(d) for d in runs]
    # Newest run that has images; a newer empty run is still being taken.
    filled = [d for d in runs if _images(d, shots)]
    latest = filled[-1] if filled else (shots if not runs else runs[-1])
    item['_shots'] = _images(latest, shots)
    item['_shot_run'] = os.path.basename(latest) if runs else None
    item['_shot_pending'] = bool(runs) and runs[-1] != latest
    gate_rows = project.gates()
    item['_gates'] = projects.gate_summary(gate_rows, name)
    item['_human'] = human_test(project.folder, name)
    if re.fullmatch(r'review-\d+', name):
        item['_review'] = reviews.details(project.folder, name, project.repo.github)


def human_test(folder, item):
    """The human-test page: the `Test here: <url>` line of plans/<item>-human-test.md (or a review guide)."""
    path = f'{folder}/plans/{item}-human-test.md'
    if item and not os.path.isfile(path):
        path = f'{folder}/plans/{item}.md'
    if not item or not os.path.isfile(path):
        return None
    text = open(path, encoding='utf-8').read()
    # Only the explicit line: a guessed URL pointed the owner at a backend port once.
    found = re.search(r'^Test here:\s*(https?://\S+)', text, re.M)
    url = found.group(1).rstrip('.,;') if found else None
    up = None
    if url and (m := re.match(r'https?://(?:localhost|127\.0\.0\.1):(\d+)', url)):
        up = proc.run(['lsof', '-nP', f'-iTCP:{m.group(1)}', '-sTCP:LISTEN']).returncode == 0
    simulators = [m.strip() for m in re.findall(r'^Simulator:\s*(.+)$', text, re.M)]
    if not simulators and (line := re.search(r'^Test here:(.*)$', text, re.M)):
        simulators = re.findall(r'"([^"]+)"', line.group(1))
    return {'file': os.path.basename(path), 'url': url, 'up': up, 'simulators': simulators}


# --- PRs and shipping ------------------------------------------------------------------------------------------

GITHUB_READERS = 8  # GitHub limits parallel calls
_FINAL_PRS = {}  # merged and released PRs: nothing about them changes any more


def restore_released(board):
    """Reuse completed deployments across panel restarts."""
    try:
        if os.path.getmtime(os.path.join(config.HOME, 'config.toml')) > board['at']:
            return  # the release rules may have changed
        restored = {}
        for project in board['projects']:
            repo = board.get('repos', {}).get(project.get('repo'), {}).get('github')
            for pr in project.get('prs', []):
                if (repo and pr.get('repo') == repo and isinstance(pr.get('number'), int)
                        and pr.get('state') == 'MERGED' and pr.get('merge_sha')
                        and (pr.get('release') or {}).get('state') == 'released'):
                    restored[repo, pr['number']] = pr
    except (AttributeError, TypeError, KeyError, OSError):
        return  # A missing config or an incompatible snapshot must never prevent collection.
    _FINAL_PRS.update(restored)


def read_pr(project, number, errors):
    key = (project.repo.github, number)
    if key in _FINAL_PRS:
        return _FINAL_PRS[key]
    try:
        pr = {'number': number, **gh.pr_state(number, project.repo.github)}
    except gh.GhError as error:
        errors[f'pr:{number}'] = str(error)
        return None
    if pr['state'] == 'MERGED':
        pr['release'] = gh.release_state(pr, shipping.release_settings(project.repo_id), project.repo.base)
        if pr['release']['state'] == 'released':
            _FINAL_PRS[key] = pr
    return pr


def read_prs(project_list, errors):
    """{project id: its PRs}. A PR costs several GitHub calls and the first refresh after a start reads them all, so the
    PRs of all projects are read side by side."""
    wanted = [(project, number) for project in project_list
              for number in sorted({n for item in project.board.items for n in projects.pr_numbers(item)})]
    found = {project.id: [] for project in project_list}
    with ThreadPoolExecutor(max_workers=GITHUB_READERS) as pool:
        for (project, _), pr in zip(wanted, pool.map(lambda pair: read_pr(*pair, errors), wanted)):
            if pr:
                found[project.id].append(pr)
    return found


def releases_data(errors):
    """The Releases tab: the releases adapter's `status` of each repo where the area is on, each app tagged with
    its repo. None when no repo has the area on (the tab is hidden)."""
    cfg = config.load()
    repos = [r for r in cfg.repos if cfg.area('releases', r.id)]
    if not repos:
        return None
    out = []
    for repo in repos:
        try:
            apps = areas.call('releases', 'status', repo_id=repo.id, timeout=120) or []
        except areas.AreaUnavailable as error:
            errors[f'releases:{repo.id}'] = str(error)
            continue
        out += [{**app, 'repo': repo.id} for app in apps]
    return out


def history():
    """Finished work for the History tab: every item of a closed project, and the DONE items of an active one.
    Read from the boards only, so it costs no GitHub call."""
    out = []
    for project in projects.all_projects():
        board = project.board
        done = [item for item in board.items if not project.active or phases.parse(item.get('Phase'))['phase'] == 'DONE']
        if not done:
            continue
        log = board.sections.get('Log', [])
        rows = []
        for item in done:
            name = item.get('Item', '')
            when = next((line[:16] for line in reversed(log) if name in line and re.match(r'\d{4}-\d\d-\d\d', line)), '')
            rows.append({'item': name, 'issues': selfcheck.issue_keys(item),
                         'prs': projects.pr_numbers(item), 'done': when, 'phase': item.get('Phase', '')[:80]})
        rows.sort(key=lambda r: r['done'], reverse=True)
        url = project.workflow.get('tracker_project') or ''
        out.append({'id': project.id, 'name': project.workflow.get('name', project.id), 'active': project.active,
                    'repo': project.repo_id, 'tracker_url': url if url.startswith('http') else None, 'items': rows,
                    'last': max((r['done'] for r in rows), default='')})
    out.sort(key=lambda p: p['last'], reverse=True)
    return out


def phase_from_prs(item, by_number):
    """The board phase is written by the dispatcher and can lag behind GitHub. When the item's PRs are further
    along (in the merge queue, or all merged), show that phase instead and keep the board text after it."""
    states = [by_number[n] for n in projects.pr_numbers(item) if n in by_number]
    if not states or item['_phase']['side'] in ('FAILED', 'PAUSED'):
        return
    if all(pr['state'] == 'MERGED' for pr in states):
        fact = 'SHIP_CHECK'
    elif any(pr.get('isInMergeQueue') for pr in states):
        fact = 'QUEUE'
    else:
        return
    if fact in phases.ORDER and phases.ORDER.index(fact) > item['_phase']['index']:
        item['_board_step'] = item['_phase']['phase']  # an ask names the step that the board had
        item['Phase'] = f"{fact} (from GitHub; board: {item.get('Phase', '')})"
        item['_phase'] = phases.parse(item['Phase'])


def item_keys(item):
    keys = [str(item.get('Item'))] + selfcheck.issue_keys(item)
    return [k for k in keys + [f'#{n}' for n in projects.pr_numbers(item)] if k]


def dated(line):
    """{at, text} of a line that starts with its time, or None."""
    at = projects.stamp(line)
    return {'at': at, 'text': line.split(None, 2)[2] if len(line.split(None, 2)) > 2 else ''} if at else None


def latest_logs(items, log):
    """Per item, the newest dated log line about it. A line belongs to the item it names first (by name, issue key
    or PR number). The dispatcher often appends to the log without rewriting the row, so the row alone goes stale."""
    patterns = [(item, re.compile('|'.join(re.escape(k) + r'(?![\w-])' for k in item_keys(item)))) for item in items]
    latest = {}
    for line in log:
        event = dated(line)
        hits = [(m.start(), id(item)) for item, pattern in patterns if (m := pattern.search(line))] if event else []
        if hits:
            latest[min(hits)[1]] = event
    return latest


def newest_event(item, logged):
    """The row's Last event or the newest log line about the item, whichever is later."""
    row = dated(str(item.get('Last event') or ''))
    if row and (not logged or row['at'] >= logged['at']):
        return row
    return logged


def add_ship_blockers(project, prs, errors):
    """Per item: why its open PRs are not queued (`ship_blockers`), not labelled (`label_blockers`), and the next action."""
    by_number = {pr['number']: pr for pr in prs}
    for item in project.board.items:
        open_prs = [n for n in projects.pr_numbers(item) if (by_number.get(n) or {}).get('state') == 'OPEN']
        if project.id == 'REVIEWS' or not open_prs:
            continue
        item['ship_blockers'], item['label_blockers'], item['ship_next'] = [], [], {}
        for number in open_prs:
            prefix = f'#{number}: ' if len(open_prs) > 1 else ''
            try:
                status = shipping.ship_status(project, item, number)
            except gh.GhError as error:
                errors[f'ship:{number}'] = str(error)
                item['ship_blockers'].append(f'{prefix}GitHub read failed')
                continue
            item['ship_blockers'] += [prefix + b for b in status['queue_blockers']]
            item['label_blockers'] += [prefix + b for b in status['label_blockers']]
            item['ship_next'][str(number)] = status['action']


# --- services --------------------------------------------------------------------------------------------------

def service_folder(cwd, repos):
    """The folder of a local server, shown without a repo's workspaces root or the folder around its checkout."""
    roots = sorted({r.workspaces_root.rstrip('/') for r in repos} | {os.path.dirname(r.checkout.rstrip('/')) for r in repos},
                   key=len, reverse=True)
    for root in roots:
        if cwd.startswith(root + '/'):
            return cwd[len(root) + 1:]
    return cwd


def services(snap, items, errors):
    """Local dev servers with ports and Docker stacks, each tied to an item when possible. None with
    [machine] scan_services = false (the demo: it must not show this machine's own servers)."""
    if config.load().machine.get('scan_services') is False:
        return [], []
    paths = {it['_path']: (pid, it.get('Item')) for pid, it in items if it.get('_path')}
    protected = snap.protected_paths()
    out = []
    try:
        servers = machine.listening_servers()
    except proc.CommandFailed as error:
        errors['servers'] = str(error)
        servers = []
    for server in servers:
        state, why = machine.server_verdict(server, protected)
        owner = next((v for k, v in paths.items() if server['cwd'] == k or server['cwd'].startswith(k + '/')), None)
        kind = (machine.DEV_SERVER.search(server['command']) or [None])[0]
        folder = service_folder(server['cwd'], config.load().repos)
        out.append({'kind': kind, 'ports': server['ports'], 'pid': server['pid'], 'age_h': server['age_s'] // 3600,
                    'folder': folder, 'project': owner[0] if owner else None, 'item': owner[1] if owner else None,
                    'state': state, 'why': why})
    try:
        docker = machine.docker_stacks()
    except (proc.CommandFailed, json.JSONDecodeError) as error:
        errors['docker'] = str(error)
        docker = []
    return out, docker


# --- needs -----------------------------------------------------------------------------------------------------

def bad_lines(project, name):
    """The items with a line of the last day that no reader can use, in a gates or needs file ('?' when it names none).
    The file is append only, so a later correct line settles the wrong ones before it: one of the same item, or any line
    for '?'. A line without a time is as old as the next line that has one."""
    file = project.path(name)
    if not os.path.isfile(file):
        return []
    after = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(file)))
    yesterday = time.strftime('%Y-%m-%d %H:%M', time.localtime(time.time() - 86400))
    settled, bad = set(), set()
    for row in reversed(projects.parsed_lines(file)):
        after = projects.stamp((row or {}).get('time')) or after
        if after < yesterday:
            break
        item = str((row or {}).get('item') or '?')
        if row is None or (name == 'gates.jsonl' and (row.get('verdict') not in projects.VERDICTS or not row.get('step'))):
            bad |= {item} - settled
        else:
            settled |= {item, '?'}
    return sorted(bad)


def needs_rows(project_ids):
    rows = []
    for pid in project_ids:
        rows += [(pid, row) for row in projects.read_jsonl(f'{config.PROJECTS}/{pid}/needs.jsonl')]
    rows += [(None, row) for row in projects.read_jsonl(f'{config.PROJECTS}/needs.jsonl')]
    return rows


def phase_changes(project_items, path=None, now=None):
    """(project, item) -> local time ('YYYY-MM-DD HH:MM') of the last phase change this machine saw, or None if none seen yet."""
    path = path or config.PHASES_STATE
    now = now or time.strftime('%Y-%m-%d %H:%M')
    seen = atomic.read_json(path)
    out = {}
    for pid, item in project_items:
        key, parsed = f"{pid}|{item.get('Item')}", item.get('_phase') or {}
        state = parsed.get('side') or parsed.get('phase')
        old = seen.get(key)
        if old and old['phase'] != state:
            seen[key] = {'phase': state, 'since': now}
        elif not old:
            seen[key] = {'phase': state, 'since': None}
        out[(pid, item.get('Item'))] = seen[key]['since']
    if not config.shows_another_home():
        atomic.write_json(path, seen)
    return out


def revision(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def build_needs(data, alerts):
    entries = []
    project_items = [(p['id'], it) for p in data['projects'] for it in p['items']]
    since = phase_changes(project_items)
    for p in data['projects']:
        by_number = {pr['number']: pr for pr in p['prs']}
        for item in p['items']:
            if (found := needs.phase_entry(p['id'], item, since.get((p['id'], item.get('Item'))))):
                entries.append(found)
            for number in projects.pr_numbers(item):
                if (found := needs.release_entry(p['id'], item.get('Item'), number, (by_number.get(number) or {}).get('release'))):
                    entries.append(found)
    rows = needs_rows([p['id'] for p in data['projects']])
    by_project = {}
    for pid, row in rows:
        by_project.setdefault(pid, []).append(row)
    for pid, requests in by_project.items():
        steps = {it['Item']: it.get('_board_step') or it['_phase']['phase'] for p, it in project_items if p == pid}
        entries += needs.ask_entries(pid, requests, {it: t for (p, it), t in since.items() if p == pid}, steps)
    entries += needs.watchdog_entries(alerts)
    writes = config.load().writes
    resolved = {(pid, key) for pid, requests in by_project.items()
                for key in needs.resolved_ids(requests) | needs.settled_write_asks(requests, writes)}
    merged = needs.merge(e for e in entries if (e['project'], e['id']) not in resolved)
    names = {p['id']: p['name'] for p in data['projects']}
    paths = {(pid, it.get('Item')): it.get('_path') for pid, it in project_items}
    agents = {}
    for p in data['projects']:
        for worker in p.get('workers', []):
            if worker.get('item') and worker.get('live') == 'live' and worker.get('tab'):
                agents.setdefault((p['id'], worker['item']), worker['tab'])
    for e in merged:
        e['agent'] = agents.get((e['project'], e['item']), '')
        e['revision'] = revision(e)
        e['project_name'] = names.get(e['project'])
        e['path'] = paths.get((e['project'], e['item']))
    return merged


# --- all -------------------------------------------------------------------------------------------------------

def usage_now(errors, state):
    try:
        found = usage.read()
    except proc.CommandFailed as error:
        errors['usage'] = str(error)
        found = None
    percent = (found or {}).get('five_hour')
    return {**(found or {'five_hour': None, 'seven_day': None}),
            'cap': state.get('cap_on', usage.cap_state(percent, False)), 'cap_at': usage.CAP_ON}


def recent_actions(errors, home=None):
    """The last 50 outside writes from actions.jsonl, newest first, each with its undo hint."""
    rows, bad = actions.last(50, home=home)
    if bad:
        errors['actions'] = f'actions.jsonl: {bad} unreadable line{"s" if bad != 1 else ""} skipped'
    return rows


def item_cost(project_id, item):
    """{tokens, minutes, over} the item's agents used so far, or None without a workspace."""
    return cost.item(project_id, item, config.load().step((item.get('_phase') or {}).get('phase') or ''))


def frame(errors):
    """What the page needs to know about the setup: areas on or off, each repo's tracker, dry mode, write kinds."""
    cfg = config.load()
    on = lambda name: any(cfg.area(name, r.id) for r in cfg.repos) or bool(cfg.area(name))
    return {'areas': {name: 'on' if on(name) else 'off' for name in config.AREAS},
            'repos': {r.id: {'github': r.github, 'tracker': tracker_describe(r.id, errors)} for r in cfg.repos},
            'dry': config.dry(), 'writes': {k: 'on' if v else 'off' for k, v in cfg.writes.items()},
            'read_only': not any(cfg.writes.values())}


def dashboard_activity(data):
    """Classify cards once for both UIs. Keep the full snapshot for navigation and worker routing."""
    groups = {h['id']: h for h in data['history']}
    for project in data['projects']:
        pid = project['id']
        needs = [n for n in data['needs'] if n.get('project') == pid]
        released = {pr['number'] for pr in project['prs'] if (pr.get('release') or {}).get('state') == 'released'}
        pending = []
        active = 0
        for item in project['items']:
            phase = item['_phase']
            if phase['phase'] == 'DONE':
                item['_in_history'] = True
                continue
            numbers = projects.pr_numbers(item)
            if (pid != 'REVIEWS' and numbers and released.issuperset(numbers) and not phase.get('side')
                    and not any(n.get('item') == item['Item'] for n in needs)):
                item['_in_history'] = True
                pending.append({'item': item['Item'], 'issues': selfcheck.issue_keys(item), 'prs': numbers,
                                'phase': item.get('Phase', ''), 'done': '', 'pending': True})
            else:
                active += 1
        project['active_count'] = active
        project['show_tab'] = bool(active or needs or any(not w.get('idle') for w in project['workers'])
                                   or any(pr.get('state') == 'OPEN' for pr in project['prs']))
        if pending:
            if pid not in groups:
                group = {k: project[k] for k in ('id', 'name', 'repo', 'tracker_url', 'linear') if k in project}
                groups[pid] = dict(group, active=True, items=[], last='')
                data['history'].insert(0, groups[pid])
            groups[pid]['items'][:0] = pending


def local_preview():
    """Only local board fields. Avoid reporting zero agents, PRs or pending decisions before the first sync."""
    rows = []
    for project in projects.active_projects():
        items = [{'Item': item.get('Item'), 'Phase': item.get('Phase')} for item in project.board.items
                 if not (item.get('Phase') or '').strip().startswith('DONE')]
        rows.append({'id': project.id, 'name': project.workflow.get('name') or project.id, 'items': items})
    return dict(projects=rows, needs=[], local_only=True, at=time.time())


def collect():
    snap = snapshot.Snapshot()
    errors = dict(snap.errors)
    try:
        connected = {t['handle'] for t in orca.terminals() if t.get('connected') and t.get('handle')}
    except orca.OrcaError as error:
        errors['terminals'] = str(error)
        connected = set()
    agents = workspaces.dashboard_workers(snap.workers, connected)
    data = {'projects': [], 'dispatcher': config.dispatcher_handle(), **frame(errors)}
    prs_of = read_prs(snap.projects, errors)
    for project in snap.projects:
        url = project.workflow.get('tracker_project') or ''
        for item in project.board.items:
            add_files(project, item)
        prs = prs_of[project.id]
        by_number = {pr['number']: pr for pr in prs}
        latest = latest_logs(project.board.items, project.board.sections.get('Log', []))
        for item in project.board.items:
            phase_from_prs(item, by_number)
            item['_latest'] = newest_event(item, latest.get(id(item)))
            item['_cost'] = item_cost(project.id, item)
        data['projects'].append({
            'id': project.id, 'name': project.workflow.get('name', ''), 'tracker_url': url if url.startswith('http') else None,
            'tracker_project': url or None, 'repo': project.repo.id,
            'tracker': tracker_describe(project.repo_id, errors) if url or quick.is_quick(project.id) else {},
            'issues': tracker_issues(project, errors),
            'workers': agents[project.id],
            'prs': prs, 'items': project.board.items, 'log': project.board.log(),
            'bad_lines': {name: bad for name in ('gates.jsonl', 'needs.jsonl') if (bad := bad_lines(project, name))}})
    with ThreadPoolExecutor(max_workers=GITHUB_READERS) as pool:
        list(pool.map(lambda project: add_ship_blockers(project, prs_of[project.id], errors), snap.projects))
    items = [(p['id'], it) for p in data['projects'] for it in p['items']]
    data['services'], data['docker'] = services(snap, items, errors)
    state = atomic.read_json(config.AUTOPILOT_STATE)
    data['usage'] = usage_now(errors, state)
    data['phase_table'] = phases.table()
    data['releases'] = releases_data(errors)
    for app in data['releases'] or ():
        app['revision'] = revision(app)
    data['history'] = history()
    try:
        sessions = orca.workspace_agents()
    except orca.OrcaError as error:
        errors['sessions'] = str(error)
        sessions = []
    workspaces.match_dashboard_agents(data['projects'], sessions)
    # Read alerts after the slow network calls so a repaired warning doesn't return on refresh.
    watchdog = atomic.read_json(config.WATCHDOG_STATE)
    alerts = watchdog.get('alerts', [])
    data['watchdogAt'] = watchdog.get('checked_at')
    data['needs'] = build_needs(data, alerts)
    dashboard_activity(data)
    data['actions'] = recent_actions(errors)
    data['doctor'] = [dataclasses.asdict(c) for c in doctor.checks(fast=True) if not c.ok]
    data['autopilot'] = {'checked': state.get('checked')}
    data['errors'] = errors
    return data
