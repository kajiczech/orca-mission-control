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
    """Workers of the item: title starts with its name or names one of its issues, or they run in its workspace."""
    low = str(item.get('Item')).lower()
    keys = [k.lower() for k in issue_keys(item, key_pattern(project))]
    def mine(w):
        title, space = (w.get('title') or '').lower(), (w.get('workspace') or '').lower()
        return title.startswith((low + ':', low + ' ')) or any(k in title or k in space for k in keys) or low in space
    return [w for w in project['workers'] if mine(w)]


def key_pattern(project):
    """The tracker's issue key pattern (tracker adapter `describe`), or the default `ABC-123`."""
    return (project.get('tracker') or {}).get('key_pattern') or DEFAULT_KEY


def issue_keys(item, pattern=DEFAULT_KEY):
    return sorted(set(re.findall(r'(?<![\w-])(?:' + pattern + r')(?![\w-])', str(item.get('Issues') or ''))))


INTAKE_STALE_H = 2


def intake_age_h(log, now):
    """Hours since the newest dated REVIEWS log line (a missed teammate review request goes unseen otherwise)."""
    stamps = [m.group(1) for line in log if (m := re.match(r'(?:- )?(\d{4}-\d\d-\d\d \d{1,2}:\d\d)', line))]
    if not stamps:
        return float('inf')
    return (now - time.mktime(time.strptime(max(stamps), '%Y-%m-%d %H:%M'))) / 3600


def findings(data, now=None):
    now = now or time.time()
    out = {}
    needs_by_item = {(n['project'], n['item']): n for n in data.get('needs', []) if n.get('item')}
    for p in data.get('projects', []):
        open_items = [it for it in p['items'] if phases.parse(it.get('Phase'))['phase'] != 'DONE']
        if p['id'] != 'REVIEWS' and not p.get('tracker_project'):
            out[f"no-tracker-project:{p['id']}"] = (f"{p['id']} has no tracker_project in its WORKFLOW.md: add the tracker's "
                                                    "project reference (a legacy key is not read)")
        if not open_items and p['id'] != 'REVIEWS' and p.get('issues') is not None:
            unended = [i['key'] for i in p['issues'] if i['state'] not in ENDED]
            if not unended:
                out[f"finished:{p['id']}"] = (f"{p['id']} has no open item and no open tracker issue: it is finished. "
                                              "Close it (Project lifecycle): status DONE, tracker project done")
            else:
                out[f"idle:{p['id']}"] = (f"{p['id']} is ACTIVE but has no open item ({len(unended)} open tracker issue(s)): "
                                          "set it IDLE, or DONE if its goal is met (Project lifecycle)")
        if p['id'] == 'REVIEWS' and (age := intake_age_h(p.get('log') or [], now)) > INTAKE_STALE_H:
            out['reviews-intake:REVIEWS'] = (f"REVIEWS intake last logged {int(age)} h ago: read the reviewers' DMs and "
                                             "GitHub review requests now (reference/reviews.md), log one line per tick")
        tracked = {i['key']: i['state'] for i in (p.get('issues') or [])}
        pattern = key_pattern(p)
        for it in p['items']:
            name, phase = it.get('Item'), str(it.get('Phase') or '')
            parsed = phases.parse(phase)
            done = parsed['phase'] == 'DONE'
            approved_review = p['id'] == 'REVIEWS' and phase == 'APPROVED' and any(
                name == f"review-{pr.get('number')}" and pr.get('reviewDecision') == 'APPROVED'
                for pr in p.get('prs', []))
            if parsed['unknown'] and not approved_review:
                out[f"unknown-phase:{p['id']}:{name}"] = (
                    f"{name} has the phase {parsed['unknown']}, which is no step of the workflow (config.toml [[steps]]) "
                    "and no alias: write a step name, or add the step or an alias")
            states = {k: tracked[k] for k in issue_keys(it, pattern) if k in tracked}
            if done and (open_keys := [f"{k} is {s}" for k, s in states.items() if s not in ENDED]):
                out[f"tracker-open:{p['id']}:{name}"] = f"{name} is DONE on the board but in the tracker {', '.join(open_keys)}: align them"
            if not done and states and all(s in ENDED for s in states.values()) and 'SHIP_CHECK' not in phase:
                out[f"tracker-ended:{p['id']}:{name}"] = (f"{name} is {phase[:30]} on the board but all its tracker issues are "
                                                          "done or canceled: align them")
            need = needs_by_item.get((p['id'], name))
            if need and need['kind'] == 'phase':
                if not item_agents(p, it):
                    out[f"no-agent:{p['id']}:{name}"] = (f"{name} waits for the owner but has no agent the owner can talk to: "
                                                       "start the selected Orca item agent in its workspace with the design loaded")
                if GENERIC_NEED.search(need['text'] or '') or len(need['text'] or '') < 25:
                    out[f"vague-need:{p['id']}:{name}"] = (f"Needs-you entry of {name} says only '{need['text']}': write what to read "
                                                         "(link) and the choices with your recommendation in its 'Waiting for' cell")
    for check in data.get('doctor') or []:
        out[f"doctor:{check['name']}"] = f"{check['message']}; fix: {check['fix']}"
    for n in data.get('needs', []):
        since = n.get('since')
        if n['kind'] == 'ask' and since:
            try:
                age_h = (now - time.mktime(time.strptime(since, '%Y-%m-%d %H:%M'))) / 3600
            except ValueError:
                continue
            if age_h > STALE_ASK_H:
                out[f"old-ask:{n['id']}"] = (f"ask '{n['text'][:60]}' ({n.get('item') or 'no item'}) is open for {int(age_h)} h: "
                                             "check it is still needed, else append its resolve line")
    return out
