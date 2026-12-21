"""The review bot's verdict on a PR, from its GitHub reviews. The newest APPROVED or CHANGES_REQUESTED review counts;
a CHANGES_REQUESTED review with the lock marker means the bot is still reviewing."""
import json
import os
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(PLUGIN, 'bin'))
from lib import proc  # noqa: E402


def verdict(reviews, requested, bot):
    login, marker = bot.get('login', ''), bot.get('lock_marker') or ''
    mine = [r for r in reviews if (r.get('user') or {}).get('login') == login
            and r.get('state') in ('APPROVED', 'CHANGES_REQUESTED')]
    if not mine:
        waiting = any(u.get('login') == login for u in (requested or {}).get('users') or [])
        return 'PENDING' if waiting else 'NONE'
    newest = max(mine, key=lambda r: r.get('submitted_at') or '')
    if newest['state'] == 'APPROVED':
        return 'APPROVED'
    return 'LOCKED' if marker and marker in (newest.get('body') or '') else 'CHANGES'


def read(repo, number, run=proc.run):
    out = []
    for path in (f"repos/{repo['github']}/pulls/{number}/reviews?per_page=100",
                 f"repos/{repo['github']}/pulls/{number}/requested_reviewers"):
        result = run(['gh', 'api', path], timeout=60)
        if result.returncode != 0:
            raise SystemExit(f'approval-bot: {(result.stderr or result.stdout).strip()[:300]}')
        out.append(json.loads(result.stdout or 'null'))
    return out
