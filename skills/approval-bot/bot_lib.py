"""The review bot's verdict on a PR, from its GitHub reviews. Its newest review that decides counts; a dismissed one
decides nothing. A CHANGES_REQUESTED review with the lock marker means the bot is still reviewing."""
import os
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(PLUGIN, 'bin'))
from lib import gh  # noqa: E402


def verdict(reviews, requested, bot):
    login, marker = bot.get('login', ''), bot.get('lock_marker') or ''
    mine = [r for r in reviews if (r.get('user') or {}).get('login') == login
            and r.get('state') in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED')]
    newest = max(mine, key=lambda r: r.get('submitted_at') or '', default=None)
    if not newest or newest['state'] == 'DISMISSED':
        waiting = any(u.get('login') == login for u in (requested or {}).get('users') or [])
        return 'PENDING' if waiting else 'NONE'
    if newest['state'] == 'APPROVED':
        return 'APPROVED'
    return 'LOCKED' if marker and marker in (newest.get('body') or '') else 'CHANGES'


def read(repo, number):
    """(every review of the PR, the requested reviewers)."""
    path = gh.repo_path(f'pulls/{number}', repo['github'])
    try:
        return gh.api(f'{path}/reviews?per_page=100', paginate=True), gh.api(f'{path}/requested_reviewers')
    except gh.GhError as error:
        raise SystemExit(f'approval-bot: {error}') from error
