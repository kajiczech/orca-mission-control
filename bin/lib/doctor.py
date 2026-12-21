"""mc-doctor: is this machine ready? Tools, logins, wrappers, adapters, Orca terminals, the playbook, the dashboard.
Each check gives one fix line. Nothing here writes, except that a stale playbook is rebuilt (build.ensure)."""
import dataclasses
import os
import shutil
import sys
import urllib.request

from lib import areas, build, config, migrate, orca, panel, proc

TOOLS = {
    'git': 'install git (xcode-select --install)',
    'gh': 'install the GitHub CLI: https://cli.github.com, then gh auth login',
    'orca': 'install Orca and put its CLI on PATH (Orca > Settings > Command line tool)',
    'lsof': 'lsof ships with macOS; check your PATH',
}
WRAPPERS = ('linear-gql', 'sentry-api', 'mc-key', 'mc-build', 'mc-scan', 'mc-doctor', 'mc-ignore-check')
REQUIRED_AREAS = ('tracker', 'approval', 'audit')


@dataclasses.dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    message: str = ''
    fix: str = ''

    def line(self):
        return f'OK    {self.name}' if self.ok else f'FAIL  {self.name}: {self.message}\n      fix: {self.fix}'


def python_check(version=None):
    version = version or sys.version_info
    ok = tuple(version[:2]) >= (3, 11)
    return Check('python', ok, f'python {version[0]}.{version[1]} is older than 3.11',
                 'install Python 3.11 or newer and put it first on PATH (it must give `python3`)')


def tool_checks(which=shutil.which):
    return [Check(f'tool:{name}', bool(which(name)), f'{name} is not on PATH', fix) for name, fix in TOOLS.items()]


def gh_scope_check(run=proc.run):
    result = run(['gh', 'auth', 'status'], timeout=30)
    text = result.stdout + result.stderr
    if result.returncode != 0:
        return Check('gh:login', False, 'gh is not logged in', 'gh auth login (with the repo scope)')
    ok = "'repo'" in text or '"repo"' in text
    return Check('gh:scope', ok, 'the gh token has no repo scope', 'gh auth refresh -s repo')


def wrapper_checks(plugin=None):
    plugin = plugin or config.PLUGIN
    return [Check(f'wrapper:{name}', os.access(os.path.join(plugin, 'bin', name), os.X_OK), f'bin/{name} is not executable',
                  f'chmod +x {os.path.join(plugin, "bin", name)}') for name in WRAPPERS]


def config_checks(home=None):
    """Problems of config.toml as checks: an old or newer format, does not load, no repo, a required area without a
    handler, no owner login."""
    try:
        text = open(os.path.join(os.path.realpath(home or config.HOME), 'config.toml'), encoding='utf-8').read()
        old = migrate.problem(text)
    except (OSError, migrate.MigrateError):
        old = None
    if old:
        return [Check('config:version', False, *old)]
    try:
        cfg = config.load(home)
    except config.ConfigError as error:
        return [Check('config', False, str(error), 'run the mission-control-setup skill, or fix config.toml')]
    out = [Check('config:repos', bool(cfg.repos), 'no [[repos]] in config.toml', 'run setup and name at least one repo')]
    for area in REQUIRED_AREAS:
        out.append(Check(f'config:area:{area}', bool(cfg.area(area)), f'no handler for the required area {area}',
                         f'set [areas.{area}] skill (reference/areas.md)'))
    out.append(Check('config:owner', bool(cfg.owner.get('github_login')), 'no [owner] github_login',
                     'set [owner] github_login (scripts then need no gh call to find it)'))
    return out


def _handlers(cfg):
    """Global handlers and explicit repo overrides, including areas enabled only in one repo."""
    for area in config.AREAS:
        yield area, None
        for repo in cfg.repos:
            if area in repo.areas:
                yield area, repo.id


def adapter_checks(home=None):
    out = []
    try:
        cfg = config.load(home)
    except config.ConfigError:
        return out
    for area, repo_id in _handlers(cfg):
        name = f'area:{area}' + (f':{repo_id}' if repo_id else '')
        try:
            folder = areas.skill_dir(area, repo_id, home)
        except areas.AreaUnavailable as error:
            section = f'repo {repo_id}' if repo_id else 'config.toml'
            out.append(Check(name, False, str(error), f'fix the {area} skill in {section}, or install the handler'))
            continue
        adapter = os.path.join(folder, 'adapter') if folder else ''
        if adapter and os.path.exists(adapter):
            out.append(Check(name, os.access(adapter, os.X_OK), f'{adapter} is not executable', f'chmod +x {adapter}'))
    return out


def terminal_checks(terminals=None):
    handle = config.dispatcher_handle()
    if not handle:
        return [Check('orca:dispatcher', False, 'no dispatcher terminal handle', 'start the dispatcher (reference/owner.md)')]
    try:
        if terminals is None:
            terminals = orca.terminals()
    except orca.OrcaError as error:
        return [Check('orca:dispatcher', False, f'Orca cannot be read: {str(error)[:120]}', 'start Orca and check `orca terminal list`')]
    alive = any(t.get('handle') == handle for t in terminals)
    return [Check('orca:dispatcher', alive, f'the dispatcher terminal {handle} is gone', 'start the dispatcher again (reference/owner.md)')]


def playbook_check(home=None):
    try:
        rebuilt = build.ensure(home)
    except (build.BuildError, config.ConfigError) as error:
        return Check('playbook', False, str(error), 'fix the source it names, then bin/mc-build')
    return Check('playbook', True, 'rebuilt' if rebuilt else '')


def dashboard_check(port=None, home=None):
    if panel.recent(home):
        return Check('panel', True)
    if panel.live(home):
        return Check('panel', False, 'waiting for a fresh sidebar snapshot', 'open the Mission Control panel')
    try:
        port = port or config.load(home).dashboard_port
    except config.ConfigError:
        return Check('dashboard', False, 'no config.toml, so no dashboard port', 'run the mission-control-setup skill')
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=10) as response:
            if response.headers.get('X-Mission-Control-Home') != config.dashboard_id(home):
                return Check('dashboard', False, f'port {port} did not identify this Mission Control home',
                             'check the running dashboard or choose a free [home] dashboard_port and restart it')
            return Check('dashboard', True)
    except OSError:
        return Check('dashboard', False, f'nothing answers on port {port}', 'the watchdog starts it; or run bin/dashboard')


def checks(home=None, fast=False):
    """Every check. fast: only local ones (no gh, no Orca, no dashboard, no rebuild), for the dashboard's self-check."""
    out = [python_check(), *tool_checks(), *wrapper_checks(), *config_checks(home), *adapter_checks(home)]
    if not fast:
        out += [gh_scope_check(), *terminal_checks(), playbook_check(home), dashboard_check(home=home)]
    return out


def permissions(home=None, plugin=None):
    """Claude Code allow rules for the wrappers and adapters in use. Printed for the owner; never written."""
    plugin = plugin or config.PLUGIN
    rules = [f'Bash({os.path.join(plugin, "bin", name)}:*)' for name in WRAPPERS]
    cfg = config.load(home)
    for area, repo_id in _handlers(cfg):
        folder = areas.skill_dir(area, repo_id, home)
        if folder and os.path.isfile(os.path.join(folder, 'adapter')):
            rules.append(f'Bash({os.path.join(folder, "adapter")}:*)')
    return list(dict.fromkeys(rules))
