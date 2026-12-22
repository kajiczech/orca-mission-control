"""Checks the dashboard's own /api data against itself and the tracker, so drift reaches the dispatcher before the owner sees it.

Each rule returns {key: text}. The watchdog sends a finding that lasts past its grace time to the dispatcher. A new text
counts as a new finding, so no text holds an age or another number that changes by itself."""
import re
import time

from lib import phases, projects, quick


ENDED = {'DONE', 'CANCELED'}
DEFAULT_KEY = r'[A-Z][A-Z0-9]*-\d+'
STALE_ASK_H = 24
GENERIC_NEED = re.compile(r'^\s*(owner\s+)?(plan\s+)?sign-?off( pending)?\b|^\s*signoff[_ ]owner\s*$', re.I)


def item_agents(project, item):
    """The open agents of an item: matched to it by collect, or unmatched ones in its workspace."""
    return [w for w in project['workers'] if w.get('item') == item.get('Item')
            or (not w.get('item') and w.get('path') and w['path'] == item.get('_path'))]


def key_pattern(project):
    """The tracker's issue key pattern (tracker adapter `describe`), or the default `ABC-123`."""
    return (project.get('tracker') or {}).get('key_pattern') or DEFAULT_KEY


def issue_keys(item, pattern=DEFAULT_KEY):
    return sorted(set(re.findall(r'(?<![\w-])(?:' + pattern + r')(?![\w-])', str(item.get('Issues') or ''))))


INTAKE_STALE_H = 2


def age_h(stamp, now):
    return (now - time.mktime(time.strptime(stamp, '%Y-%m-%d %H:%M'))) / 3600


def findings(data, now=None):
    now = now or time.time()
    out = {}
    needs = data.get('needs', [])
    waiting = {(n['project'], n['item']): n for n in needs if n.get('item') and n['kind'] == 'phase'}
    # A failed Orca read shows no agent and no workspace. It must not read as "gone".
    orca_read = not any(key.startswith(('workers:', 'tasks:', 'worktrees', 'terminals')) for key in data.get('errors') or {})
    in_use = {item['_path'] for project in data.get('projects', []) for item in project['items']
              if item.get('_path') and not finished(project, item)}
    for project in data.get('projects', []):
        out.update(intake_findings(project, now) if project['id'] == 'REVIEWS' else project_findings(project))
        for item in project['items']:
            found = {**phase_findings(project, item), **tracker_findings(project, item), **log_findings(item),
                     **need_findings(waiting.get((project['id'], item.get('Item'))))}
            if orca_read:
                found.update(workspace_findings(project, item, (project['id'], item.get('Item')) in waiting, in_use))
            out.update({f"{rule}:{project['id']}:{item.get('Item')}": text for rule, text in found.items()})
    for check in data.get('doctor') or []:
        out[f"doctor:{check['name']}"] = f"{check['message']}; fix: {check['fix']}"
    out.update(old_asks(needs, now))
    return out


def is_done(item):
    return phases.parse(item.get('Phase'))['phase'] == 'DONE'


def pull_requests(project, item):
    numbers = projects.pr_numbers({'PR': item.get('PR') or ''})
    return [pr for pr in project.get('prs') or [] if pr.get('number') in numbers] if numbers else []


def finished(project, item):
    """Nothing is left to build: the row is DONE, or every PR is merged and the row says so."""
    prs = pull_requests(project, item)
    merged = bool(prs) and all(pr.get('state') == 'MERGED' for pr in prs)
    return is_done(item) or (merged and phases.parse(item.get('Phase'))['phase'] == 'SHIP_CHECK')


def intake_findings(project, now):
    """A missed teammate review request goes unseen, so the intake must log every tick."""
    last = max(map(projects.stamp, project.get('log') or []), default='')
    if last and age_h(last, now) <= INTAKE_STALE_H:
        return {}
    last = f'last logged at {last}' if last else 'never logged'
    return {'reviews-intake:REVIEWS': f"REVIEWS intake {last}: read the reviewers' DMs and GitHub review requests now "
                                      '(reference/reviews.md), log one line per tick'}


def unverifiable(item):
    """The ship check ran, but the rest needs something that no agent has, for example a login. A reminder cannot help."""
    return ((item.get('_gates') or {}).get('SHIP_CHECK') or {}).get('last') == 'TODO'


def project_findings(project):
    pid, out = project['id'], {}
    if not project.get('tracker_project') and not quick.is_quick(pid):
        out[f'no-tracker-project:{pid}'] = f"{pid} has no tracker_project in its WORKFLOW.md: add the tracker's project reference"
    for name, items in (project.get('bad_lines') or {}).items():
        out[f'bad-lines:{pid}:{name}'] = (
            f"{pid}/{name} has lines with an unknown shape, so the dashboard and autopilot ignore them (items: {', '.join(items)}). "
            'Record the newest result of each item again with bin/mc-update: its next correct line ends this message'
            "; tell its item agent to use only bin/mc-update --gate")
    live = [str(item.get('Item')) for item in project['items'] if not is_done(item) and not unverifiable(item)
            and (prs := pull_requests(project, item)) and all((pr.get('release') or {}).get('state') == 'released' for pr in prs)]
    if live:
        out[f'released:{pid}'] = (f"released, but not DONE on the board of {pid}: {', '.join(live)}. Do the ship check of each one, "
                                  'record its SHIP_CHECK gate and set it DONE; ask the owner only when a check fails. A check that you '
                                  'cannot finish gets SHIP_CHECK=TODO with what is missing in --note: that ends this message')
    if project.get('issues') is None or not all(map(is_done, project['items'])):
        return out
    unended = [i for i in project['issues'] if i['state'] not in ENDED]
    if unended:
        out[f'idle:{pid}'] = (f'{pid} is ACTIVE but has no open item ({len(unended)} open tracker issue(s)): '
                              'set it IDLE, or DONE if its goal is met (Project lifecycle)')
    else:
        out[f'finished:{pid}'] = (f'{pid} has no open item and no open tracker issue: it is finished. '
                                  'Close it (Project lifecycle): status DONE, tracker project done')
    return out


def phase_findings(project, item):
    unknown = phases.parse(item.get('Phase'))['unknown']
    approved_review = project['id'] == 'REVIEWS' and item.get('Phase') == 'APPROVED' and any(
        item.get('Item') == f"review-{pr.get('number')}" and pr.get('reviewDecision') == 'APPROVED'
        for pr in project.get('prs', []))
    if not unknown or approved_review:
        return {}
    return {'unknown-phase': f"{item.get('Item')} has the phase {unknown}, which is no step of the workflow (config.toml "
                             '[[steps]]) and no alias: write a step name, or add the step or an alias'}


def tracker_findings(project, item):
    name, phase = item.get('Item'), str(item.get('Phase') or '')
    tracked = {i['key']: i['state'] for i in (project.get('issues') or [])}
    states = {k: tracked[k] for k in issue_keys(item, key_pattern(project)) if k in tracked}
    still_open = [f'{k} is {s}' for k, s in states.items() if s not in ENDED]
    if is_done(item) and still_open:
        return {'tracker-open': f"{name} is DONE on the board but in the tracker {', '.join(still_open)}: align them"}
    if states and not still_open and not is_done(item) and 'SHIP_CHECK' not in phase:
        return {'tracker-ended': f'{name} is {phase[:30]} on the board but all its tracker issues are done or canceled: '
                                 'align them'}
    return {}


def log_findings(item):
    """The panel, the watchdog and a new dispatcher read the row. `_latest` is the newest log line or row event.
    After the merge the panel reads the release, not the row."""
    latest, row = item.get('_latest') or {}, projects.stamp(item.get('Last event'))
    if phases.parse(item.get('Phase'))['phase'] in ('SHIP_CHECK', 'DONE') or not latest or row >= projects.stamp(latest['at']):
        return {}
    return {'row-behind-log': f"the log knows more than the row of {item.get('Item')}: {latest['at']} \"{latest['text'][:120]}\". "
                              'Bring Phase, Waiting for and Last event in line with it, in one bin/mc-update call'}


def need_findings(need):
    text = (need or {}).get('text') or ''
    if not need or (len(text) >= 25 and not GENERIC_NEED.search(text)):
        return {}
    return {'vague-need': f"Needs-you entry of {need['item']} says only '{text}': write what to read (link) and the choices "
                          "with your recommendation in its 'Waiting for' cell"}


def workspace_findings(project, item, waits_for_owner, in_use):
    """An open item has an agent the owner can talk to, its row names that agent, and a finished item has no workspace."""
    name, where, parsed = item.get('Item'), item.get('_path'), phases.parse(item.get('Phase'))
    if finished(project, item):
        return {} if not where or where in in_use else {
            'workspace-left': f"{name} is finished but its workspace {where} is open. The newest line about it in events.jsonl says "
                              'what holds it: resolve that, and it closes on the next tick'}
    if parsed['phase'] == 'SHIP_CHECK' or item.get('Phase') == 'APPROVED':
        return {}  # merged or reviewed: the workspace closes without an agent
    agents = item_agents(project, item)
    # The watchdog's own "stalled" rule covers a worker step.
    if not agents and not item.get('_open_chat') and (waits_for_owner or (where and parsed['phase'] not in phases.WORKER_PHASES)):
        return {'no-agent': f'{name} is open but has no agent the owner can talk to: start its item agent in its workspace '
                            'with the plan loaded, and keep it open'}
    named = re.findall(r'\bctx_\w+', next((v for k, v in item.items() if k.startswith('Workers')), ''))
    if agents and named and not {w.get('id') for w in agents} & set(named):
        return {'row-names-old-agent': f"the row of {name} names {', '.join(named)}, which is closed. Its open agent is "
                                       f"{', '.join(str(w.get('id')) for w in agents)}: correct the Workers cell"}
    return {}


def old_asks(needs, now):
    out = {}
    for need in needs:
        if need['kind'] != 'ask' or not need.get('since'):
            continue
        try:
            old = age_h(need['since'], now) > STALE_ASK_H
        except ValueError:
            continue
        if old:
            out[f"old-ask:{need['id']}"] = (f"ask '{need['text'][:60]}' ({need.get('item') or 'no item'}) is open since {need['since']}: "
                                            'check it is still needed, else append its resolve line')
    return out
