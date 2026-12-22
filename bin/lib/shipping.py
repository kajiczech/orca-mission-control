"""Shipping decisions, pure functions, with the approval area's settings.

Two separate decisions:
  label: may autopilot add the self-approve label? Only in approval mode BOT_THEN_LABEL, and never on a protected
         path, payments code or an approval-gate file.
  queue: may autopilot run `gh pr merge <n>`? Any PR (protected and gate files included) once it is APPROVED, by the
         label or by a person, CI is green, no thread is open and GitHub calls it mergeable."""
import re
import time

from lib import areas, config, critics, gh, phases

MONEY_PATH = re.compile(r'(^|/)[^/]*(payment|subscription|billing)[^/]*(/|$)', re.I)
OWNER_HOLD = {'SIGNOFF_OWNER', 'BLOCKED_OWNER', 'BLOCKED_APPROVAL', 'FAILED', 'PAUSED'}
MERGEABLE = {'CLEAN', 'HAS_HOOKS'}
DEFAULT_PROTECTED = ('infra/', '.github/')
BOT_BLOCKS = {'LOCKED': 'the review bot is reviewing (lock review)', 'PENDING': 'the review bot is reviewing',
              'CHANGES': 'the review bot asked for changes', 'UNAVAILABLE': 'the review bot verdict could not be read'}


def approval(repo_id=None):
    """The approval area's settings with the defaults filled in."""
    area = config.load().area('approval', repo_id)
    found = dict(area.settings if area else {})
    found.setdefault('mode', 'HUMAN')
    found.setdefault('label', '')
    found.setdefault('protected_paths', list(DEFAULT_PROTECTED))
    found.setdefault('gate_files', [])
    return found


def allowed(project, number, settings):
    """Mode BOT_THEN_LABEL with a label, and the project WORKFLOW allows the label or a `## Decisions` line names
    #<n> and the label."""
    if project.id == 'REVIEWS' or settings['mode'] != 'BOT_THEN_LABEL' or not settings['label']:
        return False
    if project.allows('self_approve_label'):
        return True
    return any(re.search(rf'#{number}\b', line) and settings['label'] in line for line in project.board.decisions())


def not_allowed(number, settings):
    if settings['mode'] != 'BOT_THEN_LABEL' or not settings['label']:
        return f"label not allowed: approval mode is {settings['mode']}"
    return (f'label not allowed: WORKFLOW allow.self_approve_label is false and no Decisions line '
            f"names #{number} with {settings['label']}")


def blocked_files(files, gate_files, protected=DEFAULT_PROTECTED):
    """(path, why) for each changed file that the label must never approve."""
    out = []
    for path in files:
        prefix = next((p for p in protected if path == p or (p.endswith('/') and path.startswith(p))), None)
        if any(path == g or (g.endswith('/') and path.startswith(g)) for g in gate_files):
            out.append((path, 'approval-gate file'))
        elif prefix:
            out.append((path, f'protected path {prefix}'))
        elif MONEY_PATH.search(path):
            out.append((path, 'payments or subscriptions'))
    return out


def same_commit(a, b):
    return bool(a and b) and len(min(a, b, key=len)) >= 7 and (a.startswith(b) or b.startswith(a))


def review_passed_on(gate_rows, item, head):
    """Our own fresh REVIEW gave PASS on exactly this head. Lines without `head` never match."""
    on_head = [g for g in gate_rows if g.get('item') == item and g.get('step') == 'REVIEW' and same_commit(g.get('head'), head)]
    return bool(on_head) and on_head[-1].get('verdict') == 'PASS'


def ci_blocker(checks):
    if not checks:
        return 'no CI checks on the head yet'
    failed = [c['name'] for c in checks if c['bucket'] in ('fail', 'cancel')]
    if failed:
        return f"CI failed or was cancelled: {', '.join(failed[:3])}"
    pending = [c['name'] for c in checks if c['bucket'] == 'pending']
    if pending:
        return f'CI still running ({len(pending)} checks)'
    return None


def open_pr_blockers(facts):
    out = []
    if facts['state'] != 'OPEN':
        return [f"PR is {facts['state'].lower()}"]
    if facts['draft']:
        out.append('PR is a draft')
    if (ci := ci_blocker(facts['checks'])):
        out.append(ci)
    if facts['unresolved_threads']:
        out.append(f"{facts['unresolved_threads']} unresolved review thread(s)")
    elif facts.get('more_threads'):
        out.append('more than 100 review threads: check by hand that all are resolved')
    return out


def owner_try_blockers(item, gate_rows, human_default):
    """The owner's try gates label AND queue. With human_test_default 'always' it needs a PASS, or a SKIP the owner
    gave (its reason names the owner); otherwise only a started try that has not passed blocks."""
    rows = [g for g in gate_rows if g.get('item') == item.get('Item') and phases.canonical(g.get('step')) == 'OWNER_TRY']
    last = rows[-1] if rows else {}
    verdict = last.get('verdict')
    if human_default == 'always' and not (verdict == 'PASS' or critics.owner_skipped(last)):
        return ['the owner has not tried it (human_test_default always): OWNER_TRY first']
    if rows and verdict not in ('PASS', 'SKIP'):
        return ['owner try not passed']
    return []


def label_blockers(facts, item, gate_rows, is_allowed, settings, verdict=None):
    """Every reason not to add the label now. Empty list = add it."""
    out = [] if is_allowed else [not_allowed(facts['number'], settings)]
    out += open_pr_blockers(facts)
    side = (item.get('_phase') or {}).get('side')
    if side in OWNER_HOLD:
        out.append(f'item is {side}')
    if not review_passed_on(gate_rows, item.get('Item'), facts['head']):
        out.append(f"no REVIEW PASS in gates.jsonl with head {facts['head'][:10]}")
    for path, why in blocked_files(facts['files'], settings['gate_files'], settings['protected_paths'])[:5]:
        out.append(f'{why}: {path}')
    if verdict in BOT_BLOCKS:
        out.append(BOT_BLOCKS[verdict])
    return out


def queue_blockers(facts, merge_allowed, held=()):
    """Every reason not to run `gh pr merge` now. Empty list = queue it."""
    out = ([] if merge_allowed else ['WORKFLOW allow.merge_queue is false']) + list(held)
    out += open_pr_blockers(facts)
    if facts['in_queue']:
        out.append('already in the merge queue')
    if facts['review_decision'] != 'APPROVED':
        out.append(f"not approved yet (review decision {facts['review_decision'] or 'none'})")
    if facts['merge_state'] not in MERGEABLE:
        out.append(f"GitHub merge state {facts['merge_state']}")
    return out


def decide(facts, item, gate_rows, label_allowed, merge_allowed, settings, human_default=None, verdict=None, pins=()):
    """{'action': 'label' | 'merge' | None, 'label_blockers': [...], 'queue_blockers': [...]}.

    settings: approval() with gate_files resolved; verdict: the review bot's state when the approval area has a bot;
    pins: critics.blockers(), the critic steps without a proven run on their pinned model."""
    labelled = bool(settings['label']) and settings['label'] in facts['labels']
    held = owner_try_blockers(item, gate_rows, human_default) + list(pins)
    label = [] if labelled else held + label_blockers(facts, item, gate_rows, label_allowed, settings, verdict)
    queue = queue_blockers(facts, merge_allowed, held)
    if not queue:
        action = 'merge'
    elif not labelled and not label and facts['review_decision'] != 'APPROVED':
        action = 'label'
    else:
        action = None
    return {'action': action, 'label_blockers': label, 'queue_blockers': queue}


_SHIP_CACHE = {}
SHIP_CACHE_S = 60


def ship_status(project, item, number, fresh=False):
    """decide() for one open PR. Facts are cached for a minute (dashboard refresh); fresh skips the cache."""
    repo = project.repo.github
    cached = _SHIP_CACHE.get((repo, project.repo_id, number))
    if fresh or not cached or time.time() - cached[0] > SHIP_CACHE_S:
        settings = approval(project.repo_id)
        if fresh and not project.allows('merge_queue') and not allowed(project, number, settings):
            return {'action': None, 'label_blockers': [not_allowed(number, settings)],
                    'queue_blockers': ['WORKFLOW allow.merge_queue is false']}
        settings['gate_files'] = gh.gate_files(repo, settings)
        cached = (time.time(), gh.ship_facts(number, repo), settings, approval_verdict(project.repo_id, number, settings))
        if not fresh:
            _SHIP_CACHE[(repo, project.repo_id, number)] = cached
    _, facts, settings, verdict = cached
    gates = project.gates()
    pins = critics.blockers(item, gates)
    found = decide(facts, item, gates, allowed(project, number, settings), project.allows('merge_queue'), settings,
                   project.workflow.get('human_test_default'), verdict, pins)
    return {**found, 'pins': pins, 'facts': facts, 'label': settings['label']}


def approval_verdict(repo_id, number, settings):
    """The review bot's verdict through the approval area (only when its settings name a bot), else None."""
    if not settings.get('bot'):
        return None
    try:
        return (areas.call('approval', 'verdict', number, repo_id=repo_id) or {}).get('state')
    except areas.AreaUnavailable:
        return 'UNAVAILABLE'


def release_settings(repo_id):
    area = config.load().area('releases', repo_id)
    return dict(area.settings) if area else {}
