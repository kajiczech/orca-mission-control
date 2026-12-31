"""The Needs-you list, built from state (phases, deploys, needs.jsonl asks), minus what the owner resolved.

Every entry has a stable id. An independent decision stays separate from the item’s phase request."""
import hashlib
import time

from lib import phases, projects

GATE_OF = {'SIGNOFF_OWNER': 'SIGNOFF'}  # a side state whose question a gate line answers
ASK_BEFORE_ROW_S = 10 * 60
WRITE_OFF = 'write-off:'  # the shim's ask about a write kind that is off: this and the kind
KIND_ORDER = ['phase', 'deploy_failed', 'ask', 'watchdog']


def short_hash(text):
    return hashlib.sha1(text.encode()).hexdigest()[:10]


def entry(kind, entry_id, text, project=None, item=None, **extra):
    return {'id': entry_id, 'ids': [entry_id], 'kind': kind, 'text': text, 'project': project, 'item': item,
            'link': None, 'test': False, 'extra': [], **extra}


def phase_entry(project_id, item, since=None):
    """An entry when the item's phase needs the owner. since: when the item entered the phase ('YYYY-MM-DD HH:MM').
    The id holds the step, since and the question, so an answered request returns only with a new one."""
    parsed = item['_phase']
    if not phases.needs_owner(parsed):
        return None
    state = parsed['side'] or parsed['phase']
    gate = (item.get('_gates') or {}).get(GATE_OF.get(state, state)) or {}
    asked = max(since or '', projects.stamp(item.get('Last event')))
    if since and gate.get('last') == 'PASS' and projects.stamp(gate.get('time')) >= asked:
        return None  # the owner passed it; the row is behind
    question = item.get('Waiting for') or ''
    step = '/'.join(filter(None, (parsed['phase'], parsed['side'])))
    entry_id = f"phase:{project_id}:{item.get('Item')}:{step}:{since or 0}:{short_hash(question)}"
    return entry('phase', entry_id, question or state.replace('_', ' ').lower(),
                 project_id, item.get('Item'), phase=state, test=state in ('OWNER_TRY', 'READY'))


def release_entry(project_id, item_name, number, release):
    """A deploy that failed. Deploys waiting for approval live on the Releases tab, not in Needs you."""
    if not release or release.get('state') != 'failed':
        return None
    run = release.get('run_id') or short_hash(release.get('url') or '')
    found = entry('deploy_failed', f'deployfail:{number}:{run}', f'The deploy of #{number} failed: open the run',
                  project_id, item_name)
    found['link'] = release.get('url')
    return found


def _epoch(stamp):
    try:
        return time.mktime(time.strptime(stamp, '%Y-%m-%d %H:%M'))
    except (TypeError, ValueError):
        return 0.0


def ask_id(project_id, row):
    return row.get('id') or 'ask:' + short_hash(f"{project_id}|{row.get('time')}|{row.get('item')}|{row['ask']}")


def ask_entries(project_id, rows, phase_since=None, current_steps=None):
    """Explicit asks the dispatcher appended to needs.jsonl: {time, item, ask, link[, id]}.
    An ask that names no step is taken as answered when the item changes phase later. The dispatcher writes the ask first
    and the row right after, so a change within minutes belongs to the ask."""
    out = []
    for row in rows:
        if 'resolved' in row or not row.get('ask'):
            continue
        item = row.get('item')
        since = (phase_since or {}).get(item)
        independent = row.get('independent') is True
        if row.get('for_phase') and current_steps is not None:
            if row['for_phase'] != current_steps.get(item):
                continue
        elif not independent and since and _epoch(row.get('time')) + ASK_BEFORE_ROW_S < _epoch(since):
            continue
        found = entry('ask', ask_id(project_id, row), row['ask'], project_id, row.get('item') or None, since=row.get('time'))
        found['link'] = row.get('link')
        if independent:
            found['independent'] = True
        out.append(found)
    return out


def settled_write_asks(rows, writes):
    """The ids of the shim's asks that need no answer: the kind is on. Versions to 0.1.2 wrote a hash per command, which
    names no kind, so those are settled too."""
    return {row['id'] for row in rows if str(row.get('id', '')).startswith(WRITE_OFF)
            and writes.get(row['id'].removeprefix(WRITE_OFF), True)}


def resolved_ids(rows):
    return {row['resolved'] for row in rows if row.get('resolved')}


def watchdog_entries(alerts):
    return [entry('watchdog', 'watchdog:' + short_hash(text), f'WATCHDOG: {text}') for text in alerts]


def merge(entries, resolved=()):
    """Drop resolved entries, then fold the entries of one item into one (the most important kind first)."""
    open_entries = sorted((e for e in entries if e['id'] not in resolved), key=lambda e: KIND_ORDER.index(e['kind']))
    merged, by_item = [], {}
    for e in open_entries:
        key = (e['project'], e['item']) if e['item'] and not e.get('independent') else None
        if key and key in by_item:
            main = by_item[key]
            main['ids'].append(e['id'])
            main['extra'].append({'text': e['text'], 'link': e['link'], 'kind': e['kind']})
            main['test'] = main['test'] or e['test']
            continue
        e = {**e, 'ids': list(e['ids']), 'extra': []}
        merged.append(e)
        if key:
            by_item[key] = e
    return merged
