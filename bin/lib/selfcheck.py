"""Checks the dashboard's own /api data against itself and the tracker, so drift reaches the dispatcher before the owner sees it.

Each rule returns {key: text}. The watchdog sends a finding that lasts past its grace time to the dispatcher."""
import re
import time

from lib import phases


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
STAMP = re.compile(r'(?:- )?(\d{4}-\d\d-\d\d \d{1,2}:\d\d)')


def age_h(stamp, now):
    return (now - time.mktime(time.strptime(stamp, '%Y-%m-%d %H:%M'))) / 3600


def findings(data, now=None):
    now = now or time.time()
    out = {}
    needs = data.get('needs', [])
    waiting = {(n['project'], n['item']): n for n in needs if n.get('item') and n['kind'] == 'phase'}
    # A failed Orca read shows no agent and no workspace. It must not read as "gone".
    orca_read = not any(key.startswith(('workers:', 'tasks:', 'worktrees', 'terminals')) for key in data.get('errors') or {})
    for project in data.get('projects', []):
        out.update(intake_findings(project, now) if project['id'] == 'REVIEWS' else project_findings(project))
        for item in project['items']:
            found = {**phase_findings(project, item), **tracker_findings(project, item), **log_findings(item),
                     **need_findings(waiting.get((project['id'], item.get('Item'))))}
            if orca_read:
                found.update(workspace_findings(project, item, (project['id'], item.get('Item')) in waiting))
            out.update({f"{rule}:{project['id']}:{item.get('Item')}": text for rule, text in found.items()})
    for check in data.get('doctor') or []:
        out[f"doctor:{check['name']}"] = f"{check['message']}; fix: {check['fix']}"
    out.update(old_asks(needs, now))
    return out


def is_done(item):
    return phases.parse(item.get('Phase'))['phase'] == 'DONE'


def intake_findings(project, now):
    """A missed teammate review request goes unseen, so the intake must log every tick."""
    stamps = [m.group(1) for line in project.get('log') or [] if (m := STAMP.match(line))]
    age = age_h(max(stamps), now) if stamps else float('inf')
    if age <= INTAKE_STALE_H:
        return {}
    last = f'last logged {int(age)} h ago' if stamps else 'never logged'
    return {'reviews-intake:REVIEWS': f"REVIEWS intake {last}: read the reviewers' DMs and GitHub review requests now "
                                      '(reference/reviews.md), log one line per tick'}


def project_findings(project):
    pid, out = project['id'], {}
    if not project.get('tracker_project'):
        out[f'no-tracker-project:{pid}'] = f"{pid} has no tracker_project in its WORKFLOW.md: add the tracker's project reference"
    for name, count in (project.get('bad_lines') or {}).items():
        out[f'bad-lines:{pid}:{name}:{count}'] = (
            f'{count} line(s) of {pid}/{name} have no known shape, so the dashboard and autopilot ignore them. Write such lines '
            'only with bin/mc-update; add a correct line for a result that still matters')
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
    latest, row = item.get('_latest') or {}, STAMP.match(str(item.get('Last event') or ''))
    if phases.parse(item.get('Phase'))['phase'] in ('SHIP_CHECK', 'DONE') or not latest or (row and row.group(1) >= latest['at']):
        return {}
    return {'row-behind-log': f"the log knows more than the row of {item.get('Item')}: {latest['at']} \"{latest['text'][:120]}\". "
                              'Bring Phase, Waiting for and Last event in line with it, in one bin/mc-update call'}


def need_findings(need):
    text = (need or {}).get('text') or ''
    if not need or (len(text) >= 25 and not GENERIC_NEED.search(text)):
        return {}
    return {'vague-need': f"Needs-you entry of {need['item']} says only '{text}': write what to read (link) and the choices "
                          "with your recommendation in its 'Waiting for' cell"}


def workspace_findings(project, item, waits_for_owner):
    """An open item has an agent the owner can talk to, its row names that agent, and a DONE item has no workspace."""
    name, where, parsed = item.get('Item'), item.get('_path'), phases.parse(item.get('Phase'))
    if parsed['phase'] == 'DONE':
        shared = any(other.get('_path') == where and not is_done(other) for other in project['items'])
        return {} if not where or shared else {
            'workspace-left': f"{name} is DONE but its workspace {where} is open. The newest line about it in events.jsonl says "
                              'what holds it: resolve that, and it closes on the next tick'}
    if parsed['phase'] == 'SHIP_CHECK' or item.get('Phase') == 'APPROVED':
        return {}  # merged or reviewed: the workspace closes without an agent
    agents = item_agents(project, item)
    # The watchdog's own "stalled" rule covers a worker step.
    if not agents and (waits_for_owner or (where and parsed['phase'] not in phases.WORKER_PHASES)):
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
            age = age_h(need['since'], now)
        except ValueError:
            continue
        if age > STALE_ASK_H:
            out[f"old-ask:{need['id']}"] = (f"ask '{need['text'][:60]}' ({need.get('item') or 'no item'}) is open for {int(age)} h: "
                                            'check it is still needed, else append its resolve line')
    return out
