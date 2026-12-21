"""The Needs-you list, built from state (phases, deploys, needs.jsonl asks), minus what the owner resolved.

Every entry has a stable id. An independent decision stays separate from the item’s phase request."""
import hashlib
import re

from lib import phases

KIND_ORDER = ['phase', 'deploy_failed', 'ask', 'legacy', 'watchdog']


def short_hash(text):
    return hashlib.sha1(text.encode()).hexdigest()[:10]


def entry(kind, entry_id, text, project=None, item=None, **extra):
    return {'id': entry_id, 'ids': [entry_id], 'kind': kind, 'text': text, 'project': project, 'item': item,
            'link': None, 'legacy': kind == 'legacy', 'test': False, 'extra': [], **extra}


def phase_entry(project_id, item):
    """An entry when the item's phase needs the owner. `_round` changes when the item comes back to the owner."""
    parsed = item['_phase']
    if not phases.needs_owner(parsed):
        return None
    state = parsed['side'] or parsed['phase']
    entry_id = f"phase:{project_id}:{item.get('Item')}:{state}:{item.get('_round', 0)}"
    return entry('phase', entry_id, item.get('Waiting for') or state.replace('_', ' ').lower(),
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


def ask_entries(project_id, rows, phase_since=None, current_steps=None):
    """Explicit asks the dispatcher appended to needs.jsonl: {time, item, ask, link[, id]}.
    Only legacy asks rely on the observed phase-change time. New ones can name a step or stay independent."""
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
        elif not independent and since and (row.get('time') or '') < since:
            continue
        entry_id = row.get('id') or 'ask:' + short_hash(f"{project_id}|{row.get('time')}|{row.get('item')}|{row['ask']}")
        found = entry('ask', entry_id, row['ask'], project_id, row.get('item') or None, since=row.get('time'))
        found['link'] = row.get('link')
        if independent:
            found['independent'] = True
        out.append(found)
    return out


def resolved_ids(rows):
    return {row['resolved'] for row in rows if row.get('resolved')}


def match_items(line, project_items):
    """(project, item) pairs a free-text line names: by PR number, issue key or item name."""
    prs = set(re.findall(r'#(\d+)\b', line))
    issues = set(re.findall(r'\b([A-Z][A-Z0-9]*-\d+)\b', line))
    out = []
    for project_id, item in project_items:
        text = f"{item.get('PR', '')} {item.get('Issues', '')}"
        name = item.get('Item') or ''
        if (prs.intersection(re.findall(r'#(\d+)\b', item.get('PR', '')))
                or issues.intersection(re.findall(r'\b[A-Z][A-Z0-9]*-\d+\b', text)) or (name and name in line)):
            out.append((project_id, item))
    return out


def legacy_entries(lines, project_items):
    """Old `## Waiting for the owner` lines in index.md, during the switch-over. Marked legacy."""
    out = []
    for line in lines:
        text = line[2:] if line.startswith('- ') else line
        if not text.strip() or text.strip() == '(none)':
            continue
        hits = match_items(text, project_items)
        project_id, item = (hits[0][0], hits[0][1].get('Item')) if len(hits) == 1 else (None, None)
        out.append(entry('legacy', 'legacy:' + short_hash(text), text, project_id, item))
    return out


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
            main['legacy'] = main['legacy'] and e['legacy']
            main['test'] = main['test'] or e['test']
            continue
        e = {**e, 'ids': list(e['ids']), 'extra': []}
        merged.append(e)
        if key:
            by_item[key] = e
    return merged
