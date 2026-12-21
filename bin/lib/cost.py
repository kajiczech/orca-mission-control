"""What an item cost so far: tokens from the Claude Code session files of its workspace, minutes in its current step
from phases-seen.json. The budget duty of the autopilot and the dashboard read it."""
import datetime
import glob
import json
import os
import re
import time

from lib import config

COUNTED = ('input_tokens', 'cache_creation_input_tokens', 'output_tokens')  # cache reads are cheap and repeat each turn


def session_dir(workspace, user_home=None):
    """Claude Code keeps the sessions of a folder in ~/.claude/projects/<the path with each other character as ->."""
    return os.path.join(user_home or os.path.expanduser('~'), '.claude', 'projects', re.sub(r'[^A-Za-z0-9]', '-', workspace))


def _epoch(stamp):
    try:
        return datetime.datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
    except (AttributeError, ValueError):
        return None


def tokens(workspace, since=None, user_home=None):
    """Tokens of every session in the workspace, only turns at or after `since` (epoch seconds) when given."""
    total = 0
    for path in glob.glob(os.path.join(session_dir(workspace, user_home), '*.jsonl')):
        try:
            lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
        except OSError:
            continue
        for line in lines:
            if '"usage"' not in line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            usage = (row.get('message') or {}).get('usage') if isinstance(row, dict) else None
            if not isinstance(usage, dict):
                continue
            if since is not None and (_epoch(row.get('timestamp')) or 0) < since:
                continue
            total += sum(int(usage.get(k) or 0) for k in COUNTED)
    return total


def step_since(project_id, item_name, path=None):
    """Epoch seconds when the item entered its current step, from phases-seen.json, or None."""
    try:
        seen = json.load(open(path or config.PHASES_STATE))
    except (OSError, ValueError):
        return None
    since = (seen.get(f'{project_id}|{item_name}') or {}).get('since')
    try:
        return time.mktime(time.strptime(since, '%Y-%m-%d %H:%M')) if since else None
    except ValueError:
        return None


def item(project_id, item_row, step=None, now=None, seen_path=None, user_home=None):
    """{tokens, minutes, step_tokens, over} or None without a workspace. `over` names the budget passed, or ''."""
    workspace = item_row.get('_path')
    if not workspace:
        return None
    since = step_since(project_id, item_row.get('Item'), seen_path)
    minutes = ((now or time.time()) - since) / 60 if since else 0.0
    step_tokens = tokens(workspace, since, user_home) if since else 0
    over = ''
    if step and step.budget_tokens and step_tokens > step.budget_tokens:
        over = f'{step.name}: {step_tokens} tokens, budget {step.budget_tokens}'
    elif step and step.budget_minutes and minutes > step.budget_minutes:
        over = f'{step.name}: {round(minutes)} minutes, budget {step.budget_minutes}'
    return {'tokens': tokens(workspace, None, user_home), 'minutes': round(minutes, 1), 'step_tokens': step_tokens,
            'over': over}
