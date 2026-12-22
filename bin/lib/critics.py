"""Proof that a critic step ran on the model that config.toml pins for it.

A sub-agent takes the model of the agent that starts it, and an agent can forget the pin. So nobody is asked: Claude
Code's session files say which model wrote each reply. A run belongs to a step when its first message has the step's line."""
import glob
import json
import os
import re

from lib import config, cost, phases

LINE = 'Mission Control step: '


def pinned(step):
    """Only runs of Claude Code can be checked."""
    return bool(step and step.on and step.model and step.agent == 'claude' and step.name in config.CRITIC_STEPS)


def instruction(step):
    return (f'Pinned model: run this step only in a fresh {step.agent} sub-agent or worker with model `{step.model}`, whatever '
            f'model you run on. Its prompt has the line `{LINE}{step.name}`. Without such a run, `bin/mc-update` refuses the '
            'PASS and autopilot does not ship. Only the owner can skip the step.')


def _rows(path):
    with open(path, encoding='utf-8', errors='replace') as lines:
        for line in lines:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict) and isinstance(row.get('message'), dict):
                yield row.get('type'), row['message']


def _text(content):
    if isinstance(content, str):
        return content
    return '\n'.join(part.get('text') or '' for part in content or () if isinstance(part, dict))


def models_of(path, step_name):
    """The models that replied in this run, or None when it is not a run of the step."""
    rows = _rows(path)
    first = next((message for kind, message in rows if kind == 'user'), {})
    if not re.search(rf'^\s*{re.escape(LINE + step_name)}\s*$', _text(first.get('content')), re.M):
        return None
    return {message.get('model') for kind, message in rows if kind == 'assistant'} - {None, '<synthetic>'}


def newest_run(workspace, step_name):
    """The models of the newest run of the step in the workspace, or None without a run."""
    files = glob.glob(os.path.join(cost.session_dir(workspace), '**', '*.jsonl'), recursive=True)
    for path in sorted(files, key=os.path.getmtime, reverse=True):
        if (models := models_of(path, step_name)) is not None:
            return models
    return None


def matches(pin, model):
    """`opus` fits every Opus version; a full id fits only itself."""
    return pin == model or pin in model.split('-')


def problem(step, workspace):
    """Why the step has no proven run on its pinned model, or None."""
    models = newest_run(workspace, step.name) if workspace else None
    if models and all(matches(step.model, model) for model in models):
        return None
    if not workspace:
        found = 'the item has no workspace to check'
    elif models is None:
        found = 'no such run is in the workspace'
    else:
        found = f"the newest run used {', '.join(sorted(models)) or 'no model yet'}"
    return f'{step.name} must run on {step.model}: {found}'


def blockers(item, gate_rows):
    """Why a pinned critic step holds the item: no PASS, or a PASS without a proven run. The owner can skip one."""
    out = []
    for step in filter(pinned, config.load().steps):
        rows = [g for g in gate_rows if g.get('item') == item.get('Item') and phases.canonical(g.get('step')) == step.name]
        last = rows[-1] if rows else {}
        if owner_skipped(last):
            continue
        if last.get('verdict') != 'PASS':
            out.append(f'{step.name} has not passed (its model is pinned to {step.model})')
        elif why := problem(step, item.get('_path')):
            out.append(why)
    return out


def owner_skipped(gate):
    return gate.get('verdict') == 'SKIP' and 'owner' in f"{gate.get('reason', '')} {gate.get('note', '')}".lower()
