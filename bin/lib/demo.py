"""Demo mode: a home with a sample repo, issue files and a board with one item at each default step, all in a dry run."""
import json
import os

from lib import config, ignore

TITLES = {
    'DESIGN': 'Gift cards', 'PLAN_REVIEW': 'Saved carts', 'SIGNOFF': 'Order history export', 'BUILDING': 'Discount codes',
    'OWNER_TRY': 'Dark mode', 'AUDIT': 'Search filters', 'REVIEW': 'Address book', 'MANUAL_TEST': 'Checkout errors',
    'PUSHED': 'Stock alerts', 'SHEPHERD': 'Price rounding fix', 'APPROVAL': 'Wishlist', 'QUEUE': 'Shipping estimate',
    'SHIP_CHECK': 'Faster product page', 'DONE': 'Newsletter opt-in',
}
STATE = {'DESIGN': 'IN_PROGRESS', 'PUSHED': 'IN_REVIEW', 'SHEPHERD': 'IN_REVIEW', 'APPROVAL': 'IN_REVIEW', 'QUEUE': 'IN_REVIEW',
         'SHIP_CHECK': 'IN_REVIEW', 'DONE': 'DONE'}
WAITING = {'SIGNOFF': 'you: sign off the plan (data model change)', 'OWNER_TRY': 'you: try it, screenshots on the dashboard',
           'APPROVAL': 'a reviewer: approval'}

CONFIG = '''version = 1

[owner]
github_login = "alice"
name = "Alice"

[home]
dashboard_port = {port}

[machine]
scan_services = false

[[repos]]
id = "shop"
github = "acme/shop"
checkout = "{checkout}"
base = "main"
orca_repo = "shop"
workspaces_root = "{home}/workspaces"

[areas.tracker]
skill = "tracker-files"

[areas.approval]
skill = "approval-human"

[areas.audit]
skill = "audit-default"
'''


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def sample_repo(path):
    """Plain files, not a git repo: under MC_DRY a `git init` is a refused write."""
    _write(os.path.join(path, 'README.md'), '# shop\n\nA sample shop for the Mission Control demo.\n')
    _write(os.path.join(path, 'AGENTS.md'), '# Rules\n\n- Test first.\n')


def make(home, port=8790):
    """Create the demo home. Returns the home path."""
    home = os.path.realpath(os.path.expanduser(home))
    problems = ignore.ensure(home)
    if problems:
        raise RuntimeError('; '.join(problems))
    checkout = os.path.join(home, 'sample-repo')
    if not os.path.isdir(checkout):
        sample_repo(checkout)
    _write(os.path.join(home, 'config.toml'), CONFIG.format(port=port, checkout=checkout, home=home))
    rows, gates = [], []
    for n, step in enumerate(config.DEFAULT_STEPS, start=1):
        key, title = f'SHOP-{n}', TITLES[step.name]
        _write(os.path.join(home, 'issues', f'{key}.md'),
               f'key: {key}\ntitle: {title}\nstatus: {STATE.get(step.name, "IN_PROGRESS")}\nrepo: shop\nproject: demo\n\n{title}.\n')
        phase = {'SIGNOFF': 'SIGNOFF SIGNOFF_OWNER', 'APPROVAL': 'APPROVAL BLOCKED_APPROVAL'}.get(step.name, step.name)
        item = title.lower().replace(' ', '-')
        rows.append(f'| {item} | {key} | | | | {phase} | | 1 | {WAITING.get(step.name, "")} | {step.name.lower()} started |')
        for done in config.DEFAULT_STEPS[:n - 1]:
            gates.append({'item': item, 'step': done.name, 'round': 1, 'verdict': 'PASS', 'time': '2026-12-17 09:00'})
    board = ('# Demo shop\n\nRepo: shop. Tracker: issue files (project demo).\n\n## Items\n\n'
             '| Item | Issues | Orca workspace (branch) | Ports | PR | Phase | Workers (dispatch ids) | Attempts | Waiting for | Last event |\n'
             '|---|---|---|---|---|---|---|---|---|---|\n' + '\n'.join(rows) + '\n\n## Decisions\n\n## Log\n\n'
             '- 2026-12-17 09:00 demo: one item at each step\n')
    project = os.path.join(home, 'projects', 'DEMO')
    _write(os.path.join(project, 'board.md'), board)
    _write(os.path.join(project, 'WORKFLOW.md'), '---\nname: Demo shop\nrepo: shop\ntracker_project: demo\nstatus: ACTIVE\n'
                                                 'priority: 1\nmax_active_items: 14\nhuman_test_default: changes\n---\n\n'
                                                 '# Demo shop\n\nA sample project. Nothing here is real.\n')
    _write(os.path.join(project, 'gates.jsonl'), ''.join(json.dumps(g) + '\n' for g in gates))
    _write(os.path.join(home, 'projects', 'index.md'),
           '# Projects\n\nCapacity: 3 writing workers.\n\n| Project | Name | Priority | Status | State |\n|---|---|---|---|---|\n'
           '| DEMO | Demo shop | 1 | ACTIVE | one item at each step |\n')
    return home
