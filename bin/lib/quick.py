"""The Quick tasks project of each repo: small work that has no project of its own. It is an ordinary project folder that is
always there, so a small task needs no setup. The rules for its items are in reference/quick-tasks.md."""
import os

from lib import atomic, config, projects

NAME = 'Quick tasks'
ID = 'QUICK'
BOARD = '''# {name}

## Items

| Item | Issues | Orca workspace (branch) | Ports | PR | Phase | Workers (dispatch ids) | Attempts | Waiting for | Last event |
|---|---|---|---|---|---|---|---|---|---|

## Decisions

## Log
'''


def is_quick(project_id):
    return project_id == ID or project_id.startswith(ID + '-')


def ensure(merge=False):
    """Create the missing ones; an existing folder stays as it is. merge: the owner's permission in a new home. An
    existing home gets none, because only the owner gives a project the permission to merge."""
    if config.shows_another_home():
        return
    repos = config.load().repos
    for repo in repos:
        folder = f'{config.PROJECTS}/{ID}' + (f'-{repo.id}' if len(repos) > 1 else '')
        name = NAME + (f' ({repo.id})' if len(repos) > 1 else '')
        if any(is_quick(p.id) and p.repo_id == repo.id for p in projects.all_projects()):
            continue
        os.makedirs(folder, exist_ok=True)
        atomic.create(f'{folder}/board.md', BOARD.format(name=name))
        # The workflow goes last: it makes the folder a project.
        atomic.create(f'{folder}/WORKFLOW.md', f'---\nname: {name}\nrepo: {repo.id}\nstatus: ACTIVE\nmax_active_items: 2\n'
              f'allow:\n  merge_queue: {str(merge).lower()}\n---\n')
