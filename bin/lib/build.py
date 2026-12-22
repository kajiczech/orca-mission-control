"""The playbook: one file that agents read, compiled from the core text, the hard limits, the workflow steps, the
chosen handlers and the local rules. Its header holds a hash of every source, so a stale playbook is found and rebuilt."""
import glob
import hashlib
import json
import os
import re
from pathlib import Path

from lib import areas, atomic, config, critics

FIXED_LIMITS = ('Never push to the base branch', 'Never `--admin`', 'Never merge over red checks',
                'Never put the self-approve label on')


class BuildError(RuntimeError):
    pass


def _read(path):
    return Path(path).read_text(encoding='utf-8')


def _body(skill_md):
    """A SKILL.md without its front matter."""
    return re.sub(r'\A---\n.*?\n---\n', '', _read(skill_md), count=1, flags=re.S).strip()


def plugin_version(plugin):
    try:
        return json.loads(_read(os.path.join(plugin, 'orca-plugin.json'))).get('version', '0')
    except (OSError, ValueError):
        return '0'


def _handlers(cfg, home):
    """Group repositories by the handler they actually use. Never print an overridden default."""
    for area in config.AREAS:
        selected = {}
        for repo in cfg.repos:
            try:
                folder = areas.skill_dir(area, repo.id, home)
            except (areas.AreaUnavailable, config.ConfigError) as error:
                raise BuildError(str(error)) from error
            if folder:
                selected.setdefault(folder, []).append(repo)
        for folder, owners in selected.items():
            yield area, os.path.join(folder, 'SKILL.md'), owners


def _step_part(step, home, skill):
    """(source path or None, text) of one step: the local spec wins over the shipped one."""
    path = os.path.join(home, 'local', 'steps', step.spec) if step.spec else os.path.join(skill, 'steps', f'{step.name}.md')
    if step.spec and not os.path.isfile(path):
        raise BuildError(f'step {step.name}: spec local/steps/{step.spec} not found')
    text = _read(path).strip() if os.path.isfile(path) else f'### {step.name}'
    text += f'\n\nDriver: {step.driver}.'
    extra = [f'{k}: {v}' for k, v in (('agent', step.agent), ('model', step.model), ('effort', step.effort),
                                       ('budget_tokens', step.budget_tokens), ('budget_minutes', step.budget_minutes)) if v]
    if critics.pinned(step):
        extra.append(critics.instruction(step))
    return (path if os.path.isfile(path) else None), text + ('\n\n' + ', '.join(extra) if extra else '')


def sources(home, plugin=None):
    """(parts, paths): the playbook parts in order, and every source file read (config.toml first)."""
    plugin = plugin or config.PLUGIN
    skill = os.path.join(plugin, 'skills', 'mission-control')
    try:
        cfg = config.load(home)
    except config.ConfigError as error:
        raise BuildError(f'config.toml: {error}') from error
    paths = [os.path.join(home, 'config.toml')]
    parts = []

    def add(path, text=None):
        paths.append(path)
        parts.append((text if text is not None else _read(path)).strip())

    for path in sorted(glob.glob(os.path.join(skill, 'core', '[0-9]*.md'))):
        add(path)
    limits = os.path.join(skill, 'core', 'hard-limits.md')
    add(limits)
    missing = [line for line in FIXED_LIMITS if line not in parts[-1]]
    if missing:
        raise BuildError('the playbook lacks the fixed hard limits: ' + '; '.join(missing))
    local_limits = os.path.join(home, 'local', 'hard-limits.md')
    if os.path.isfile(local_limits):
        add(local_limits)
    parts.append('## Workflow steps\n\nThe steps of this installation, in order. Each spec says what happens and its gate.')
    for step in cfg.steps_on():
        path, text = _step_part(step, home, skill)
        if path:
            paths.append(path)
        parts.append(text)
    for area, path, owners in _handlers(cfg, home):
        scope = ', '.join(f'`{r.id}` ({r.github}, base `{r.base}`)' for r in owners)
        add(path, f'<!-- area: {area} -->\n**{area} applies only to {scope}.**\n\n' + _body(path))
    for path in sorted(glob.glob(os.path.join(home, 'local', '*.md'))):
        if os.path.basename(path) != 'hard-limits.md':
            add(path)
    return parts, paths


def digest(paths, plugin):
    h = hashlib.sha256(plugin_version(plugin).encode())
    for path in paths:
        h.update(b'\0' + os.path.basename(path).encode() + b'\0')
        h.update(Path(path).read_bytes())
    return h.hexdigest()


def _render(home=None, plugin=None):
    """Compile the exact expected document, including the source digest."""
    home = home or config.HOME
    plugin = plugin or config.PLUGIN
    parts, paths = sources(home, plugin)
    body = '\n\n'.join(parts) + '\n'
    header = (f'<!-- mission-control playbook sha256={digest(paths, plugin)} version={plugin_version(plugin)} -->\n'
              '<!-- Built by bin/mc-build. Do not edit: change the sources and build again. -->\n\n')
    return header + body


def build(home=None, plugin=None):
    target = os.path.join(home or config.HOME, 'PLAYBOOK.md')
    atomic.write(target, _render(home, plugin))
    return target


def stale(home=None, plugin=None):
    home = home or config.HOME
    plugin = plugin or config.PLUGIN
    target = os.path.join(home, 'PLAYBOOK.md')
    try:
        found = _read(target)
    except OSError:
        return True
    return found != _render(home, plugin)


def ensure(home=None, plugin=None):
    """Rebuild the playbook when a source changed. True when it was written."""
    if not stale(home, plugin):
        return False
    build(home, plugin)
    return True
