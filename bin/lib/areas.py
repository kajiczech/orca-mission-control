"""Area handlers. The config names a handler skill per area; scripts reach an area only through its adapter.

An adapter is an executable `adapter` file in the handler's folder: `adapter <command> [args]` prints JSON on stdout.
It gets MC_SETTINGS (the handler's settings as JSON), MC_REPO (the repo as JSON, or null), MISSION_CONTROL_HOME and MC_PLUGIN."""
import dataclasses
import json
import os
import re
import sys

from lib import actions, config, proc

READ = 'READ'
ISSUE_STATES = ('BACKLOG', 'TODO', 'IN_PROGRESS', 'IN_REVIEW', 'DONE', 'CANCELED')
VERDICTS = ('NONE', 'PENDING', 'APPROVED', 'CHANGES', 'LOCKED')
# command -> READ, or the write kind that must be on. notify `send` is allowed in every mode except MC_DRY.
CONTRACT = 1  # handlers declare `contract: 1` in SKILL.md; raise it when a command or its JSON shape changes

COMMANDS = {
    'tracker': {'describe': READ, 'issues': READ, 'set-status': 'tracker'},
    'approval': {'verdict': READ},
    'audit': {},
    'releases': {'status': READ, 'approve': 'merge', 'rerun': 'merge'},
    'bugs': {'rank': READ},
    'team_reviews': {'requests': READ},
    'notify': {'send': 'notify'},
}


class AreaUnavailable(RuntimeError):
    """The handler is missing, broken, or its adapter failed. Never read this as "nothing there"."""


class UnknownCommand(ValueError):
    pass


class WriteOff(proc.CommandFailed):
    """A WRITE command whose write kind is off in config.toml [writes]."""


def candidates(skill, home):
    if '/' in skill or skill.startswith('~'):
        return [os.path.expanduser(skill)]
    return [os.path.join(home, 'local', 'skills', skill), os.path.join(config.PLUGIN, 'skills', skill)]


def front_matter(skill_md):
    text = open(skill_md, encoding='utf-8').read()
    match = re.match(r'---\n(.*?)\n---', text, re.S)
    return dict(re.findall(r'^([\w-]+):\s*(.*?)\s*$', match.group(1), re.M)) if match else {}


def skill_dir(area, repo_id=None, home=None):
    """The handler folder of an area, or None when the area is off. Raises AreaUnavailable when it is missing."""
    cfg = config.load(home)
    handler = cfg.area(area, repo_id)
    if handler is None:
        return None
    for folder in candidates(handler.skill, cfg.home):
        if os.path.isfile(os.path.join(folder, 'SKILL.md')):
            meta = front_matter(os.path.join(folder, 'SKILL.md'))
            if meta.get('area') != area:
                raise AreaUnavailable(f"{folder}/SKILL.md says area: {meta.get('area')}, but config uses it for {area}")
            if meta.get('contract') != str(CONTRACT):
                raise AreaUnavailable(f"{folder}/SKILL.md says contract: {meta.get('contract')}, but this version needs "
                                      f'contract: {CONTRACT} (reference/areas.md)')
            return folder
    raise AreaUnavailable(f'{area}: handler skill {handler.skill} not found in local/skills/ or the plugin')


def validate(area, command, data):
    """Check the adapter output against the contract (reference/areas.md). Raises AreaUnavailable."""
    def bad(why):
        raise AreaUnavailable(f'{area} {command}: {why}')
    if area == 'tracker' and command == 'issues':
        if not isinstance(data, list):
            bad('issues must be a JSON list')
        for row in data:
            if not isinstance(row, dict) or not {'key', 'title', 'state', 'url'} <= set(row):
                bad(f'issue without key, title, state or url: {row}')
            if row['state'] not in ISSUE_STATES:
                bad(f"state {row['state']} is not one of {', '.join(ISSUE_STATES)}")
    elif area == 'tracker' and command == 'describe':
        if not isinstance(data, dict) or not {'key_pattern', 'issue_url'} <= set(data):
            bad('describe must give key_pattern and issue_url')
        try:
            re.compile(data['key_pattern'])
        except (re.error, TypeError) as error:
            bad(f'key_pattern is no regular expression: {error}')
    elif area == 'approval' and command == 'verdict':
        if not isinstance(data, dict) or data.get('state') not in VERDICTS:
            bad(f"state must be one of {', '.join(VERDICTS)}")
    elif command in ('rank', 'requests', 'status') and not isinstance(data, (list, dict)):
        bad('output must be JSON')
    return data


def _check_write(kind, cfg):
    if config.dry():
        raise proc.DryRefused(f'MC_DRY=1 refuses a {kind} write')
    if kind != 'notify' and not cfg.writes.get(kind):
        raise WriteOff(f'[writes] {kind} is off in config.toml')


def _run_adapter(adapter, argv, env, timeout):
    with open(adapter, 'rb') as f:
        python = b'python' in f.readline()
    cmd = ([sys.executable, adapter] if python else [adapter]) + argv
    return proc.run(cmd, env=env, timeout=timeout)


def call(area, command, *args, repo_id=None, timeout=60, home=None):
    """Run the area's adapter. Returns the parsed JSON, or None when the area is off."""
    if command not in COMMANDS.get(area, {}):
        raise UnknownCommand(f'{area} has no adapter command {command}')
    cfg = config.load(home)
    folder = skill_dir(area, repo_id, home)
    if folder is None:
        return None
    kind = COMMANDS[area][command]
    if kind != READ:
        _check_write(kind, cfg)
    adapter = os.path.join(folder, 'adapter')
    if not os.access(adapter, os.X_OK):
        raise AreaUnavailable(f'{area}: {folder} has no adapter')
    handler = cfg.area(area, repo_id)
    repo = dataclasses.asdict(cfg.repo(repo_id)) if repo_id or len(cfg.repos) == 1 else None
    if repo:
        repo['areas'] = sorted(repo['areas'])
    env = {**os.environ, 'MC_SETTINGS': json.dumps(handler.settings), 'MC_REPO': json.dumps(repo),
           'MISSION_CONTROL_HOME': cfg.home, 'MC_PLUGIN': config.PLUGIN, 'MC_NO_ACTION_LOG': '1'}
    result = _run_adapter(adapter, [command, *map(str, args)], env, timeout)
    writes = kind not in (READ, 'notify')

    def record(undo=''):
        actions.append(kind, ['area', area, command, *map(str, args)], os.getcwd(), os.environ.get('MC_ITEM'), undo,
                       home=cfg.home, exit_code=result.returncode)
    if result.returncode != 0:
        if writes:
            record()
        raise AreaUnavailable(f'{area} {command}: exit {result.returncode}: {(result.stderr or result.stdout).strip()[:300]}')
    try:
        data = json.loads(result.stdout or 'null')
    except json.JSONDecodeError as error:
        raise AreaUnavailable(f'{area} {command}: output is not JSON: {error}') from error
    if writes:
        record((data.get('undo') if isinstance(data, dict) else None) or actions.undo_hint([], kind))
    return validate(area, command, data)
