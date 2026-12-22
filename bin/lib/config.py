"""The home folder and its config.toml. MISSION_CONTROL_HOME overrides the home (tests, dry runs on a copy).

The config holds only facts a script reads. Prose rules live in `local/*.md` and the step specs."""
import dataclasses
import functools
import hashlib
import os
import re
import tomllib

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
DEFAULT_HOME = os.path.expanduser('~/mission-control')
HOME = os.environ.get('MISSION_CONTROL_HOME') or DEFAULT_HOME
PROJECTS = f'{HOME}/projects'


def boards_home(home):
    """The home that owns the boards: another one when `projects` links into it, as in a test copy."""
    owner = os.path.dirname(os.path.realpath(f'{home}/projects'))
    linked = owner != os.path.realpath(home) and os.path.isfile(os.path.join(owner, 'config.toml'))
    return owner if linked else home


BOARDS_HOME = boards_home(HOME)
DISPATCHER_FILE = f'{HOME}/.dispatcher-terminal'
WATCHDOG_STATE = f'{HOME}/watchdog.json'
WATCHDOG_RECEIPT = f'{HOME}/.cache/watchdog-receipt.json'
AUTOPILOT_STATE = f'{HOME}/autopilot.json'
PHASES_STATE = f'{BOARDS_HOME}/phases-seen.json'
SETUP_HINT = 'run /mission-control-setup'
TITLES = {'dispatcher': 'mission-control-dispatcher', 'dashboard': 'mission-control-dashboard',
          'watchdog': 'mission-control-watchdog'}

AREAS = ('tracker', 'approval', 'audit', 'releases', 'bugs', 'team_reviews', 'notify')
REQUIRED_AREAS = ('tracker', 'approval', 'audit')
WRITE_KINDS = ('tracker', 'push', 'label', 'merge', 'approval', 'release')
DRIVERS = ('WORKER', 'OWNER', 'AUTOPILOT')
APPROVAL_MODES = ('HUMAN', 'BOT', 'BOT_THEN_LABEL')
TOP_LEVEL = ('version', 'owner', 'home', 'repos', 'steps', 'writes', 'models', 'machine', 'phases', 'areas')
REPO_KEYS = ('id', 'github', 'checkout', 'base', 'orca_repo', 'workspaces_root')


class ConfigError(ValueError):
    pass


@dataclasses.dataclass(frozen=True)
class Step:
    name: str
    driver: str
    on: bool = True
    spec: str | None = None
    model: str | None = None
    effort: str | None = None
    budget_tokens: int = 0
    budget_minutes: int = 0
    agent: str | None = None


@dataclasses.dataclass(frozen=True)
class Area:
    name: str
    skill: str
    settings: dict


@dataclasses.dataclass(frozen=True)
class Repo:
    id: str
    github: str
    checkout: str
    base: str
    orca_repo: str
    workspaces_root: str
    areas: dict


W, O, A = 'WORKER', 'OWNER', 'AUTOPILOT'
DEFAULT_STEPS = tuple(Step(name, driver) for name, driver in (
    ('DESIGN', W), ('PLAN_REVIEW', W), ('SIGNOFF', A), ('BUILDING', W), ('OWNER_TRY', O), ('AUDIT', W), ('REVIEW', W),
    ('MANUAL_TEST', W), ('PUSHED', A), ('SHEPHERD', A), ('APPROVAL', A), ('QUEUE', A), ('SHIP_CHECK', A), ('DONE', A)))
REQUIRED_STEPS = ('APPROVAL', 'QUEUE', 'SHIP_CHECK', 'DONE')
_DEFAULT_DRIVER = {s.name: s.driver for s in DEFAULT_STEPS}
# Fresh critics work beside the item's agent. Orca closes them after their report.
CRITIC_STEPS = ('PLAN_REVIEW', 'AUDIT', 'REVIEW', 'MANUAL_TEST')
STEP_KEYS = {f.name for f in dataclasses.fields(Step)}


@dataclasses.dataclass(frozen=True)
class Config:
    home: str
    version: int
    owner: dict
    repos: tuple
    steps: tuple
    writes: dict
    models: dict
    machine: dict
    phases: dict
    areas: dict
    dashboard_port: int = 8765

    def repo(self, repo_id=None):
        if repo_id is None:
            if len(self.repos) != 1:
                raise ConfigError(f'{len(self.repos)} repos in config.toml: name the repo id')
            return self.repos[0]
        found = next((r for r in self.repos if r.id == repo_id), None)
        if found is None:
            raise ConfigError(f'unknown repo id: {repo_id}')
        return found

    def area(self, name, repo_id=None):
        """The handler of an area (a repo override wins), or None when the area is off."""
        if name not in AREAS:
            raise ConfigError(f'unknown area: {name}')
        if repo_id is not None and name in self.repo(repo_id).areas:
            return self.repo(repo_id).areas[name]
        return self.areas.get(name)

    def steps_on(self):
        return [s for s in self.steps if s.on]

    def step(self, name):
        return next((s for s in self.steps if s.name == name), None)


def _table(raw, key, where='config.toml'):
    value = raw.get(key, {})
    if not isinstance(value, dict):
        raise ConfigError(f'{where}: [{key}] must be a table')
    return value


def _areas(raw, where):
    out = {}
    for name, body in raw.items():
        if name not in AREAS:
            raise ConfigError(f'{where}: unknown area: {name}')
        if not isinstance(body, dict):
            raise ConfigError(f'{where}: [areas.{name}] must be a table')
        if not body.get('skill'):
            continue  # an area with no skill is off
        settings = dict(body.get('settings') or {})
        if name == 'approval':
            settings.setdefault('mode', 'HUMAN')
            if settings['mode'] not in APPROVAL_MODES:
                raise ConfigError(f"{where}: approval mode {settings['mode']} is not one of {', '.join(APPROVAL_MODES)}")
        out[name] = Area(name, str(body['skill']), settings)
    return out


def _repos(raw):
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f'config.toml has no [[repos]] entry: {SETUP_HINT}')
    repos, seen = [], set()
    for row in raw:
        missing = [k for k in REPO_KEYS if not row.get(k)]
        if missing:
            raise ConfigError(f"[[repos]] {row.get('id', '?')}: missing {', '.join(missing)}")
        if row['id'] in seen:
            raise ConfigError(f"duplicate repo id: {row['id']}")
        seen.add(row['id'])
        repos.append(Repo(row['id'], row['github'], os.path.expanduser(row['checkout']), row['base'], row['orca_repo'],
                          os.path.expanduser(row['workspaces_root']), _areas(row.get('areas') or {}, f"repo {row['id']}")))
    return tuple(repos)


def validate_agent(row, name):
    for field in ('agent', 'model', 'effort'):
        if field in row and (not isinstance(row[field], str) or not re.fullmatch(r'[A-Za-z0-9_@][A-Za-z0-9_@./:+-]*', row[field])):
            raise ConfigError(f'{name}: invalid {field} id')
    if 'effort' in row and 'model' not in row:
        raise ConfigError(f'{name}: Orca requires a model when setting effort')


def _steps(raw):
    if not raw:
        return DEFAULT_STEPS
    steps = []
    for row in raw:
        unknown = set(row) - STEP_KEYS
        if unknown:
            raise ConfigError(f"step {row.get('name')}: unknown key {', '.join(sorted(unknown))}")
        name = str(row.get('name') or '')
        if not re.fullmatch(r'[A-Z][A-Z0-9_]*', name):
            raise ConfigError(f'step name {name!r}: use upper case letters, digits and _')
        driver = row.get('driver') or _DEFAULT_DRIVER.get(name)
        if name not in _DEFAULT_DRIVER and driver not in ('WORKER', 'OWNER'):
            raise ConfigError(f'new step {name}: driver must be WORKER or OWNER, not {driver}')
        if driver not in DRIVERS:
            raise ConfigError(f'step {name}: driver {driver} is not one of {", ".join(DRIVERS)}')
        validate_agent(row, f'step {name}')
        if type(row.get('on', True)) is not bool:
            raise ConfigError(f'step {name}: on must be true or false without quotes')
        if not isinstance(row.get('spec', ''), str):
            raise ConfigError(f'step {name}: spec must be a file name')
        for key in ('budget_tokens', 'budget_minutes'):
            if type(row.get(key, 0)) is not int or row.get(key, 0) < 0:
                raise ConfigError(f'step {name}: {key} must be a whole number, 0 for no budget')
        steps.append(Step(**{**row, 'name': name, 'driver': driver}))
    names = [s.name for s in steps]
    if len(set(names)) != len(names):
        raise ConfigError('a step name is listed twice')
    for name in REQUIRED_STEPS:
        if name not in names:
            raise ConfigError(f'required step {name} is missing (turn it off with on = false; do not remove it)')
    if [n for n in names if n in REQUIRED_STEPS] != list(REQUIRED_STEPS) or names[-1] != 'DONE':
        raise ConfigError(f"required steps must keep their order {' > '.join(REQUIRED_STEPS)}, DONE last")
    return tuple(steps)


def _pin_models(steps, models):
    """[models] can name a step: it sets the agent and model without a copy of the whole [[steps]] list."""
    by_name = {s.name: s for s in steps}
    for name, row in models.items():
        if name not in by_name:
            if name.upper() in by_name:
                raise ConfigError(f'[models]: write the step {name} in upper case: {name.upper()}')
            continue
        if not isinstance(row, dict) or not {'agent', 'model'} <= set(row) <= {'agent', 'model', 'effort'}:
            raise ConfigError(f'[models] {name}: expected {{ agent, model }} and an optional effort')
        validate_agent(row, f'[models] {name}')
        if by_name[name].agent or by_name[name].model:
            raise ConfigError(f'step {name} has its model in both [models] and [[steps]]: keep one')
        by_name[name] = dataclasses.replace(by_name[name], **row)
    return tuple(by_name.values())


def parse(raw, home):
    for key in raw:
        if key not in TOP_LEVEL:
            raise ConfigError(f'config.toml: unknown key: {key}')
    if raw.get('version') != 1:
        raise ConfigError('config.toml: version must be 1')
    areas = _areas(_table(raw, 'areas'), 'config.toml')
    for name in REQUIRED_AREAS:
        if name not in areas:
            raise ConfigError(f'config.toml: no handler for the {name} area: {SETUP_HINT}')
    writes = _table(raw, 'writes')
    unknown = set(writes) - set(WRITE_KINDS)
    if unknown:
        raise ConfigError(f"[writes]: unknown kind {', '.join(sorted(unknown))}")
    if any(type(value) is not bool for value in writes.values()):
        raise ConfigError('[writes]: use true or false without quotes')
    port = _table(raw, 'home').get('dashboard_port', 8765)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ConfigError('[home]: dashboard_port must be a number from 1 to 65535')
    models = _table(raw, 'models')
    phases = {'aliases': {}, **_table(raw, 'phases')}
    return Config(home=home, version=1, owner=_table(raw, 'owner'), repos=_repos(raw.get('repos')),
                  steps=_pin_models(_steps(raw.get('steps')), models), writes={k: writes.get(k, False) for k in WRITE_KINDS},
                  models=models, machine=_table(raw, 'machine'), phases=phases, areas=areas,
                  dashboard_port=port)


@functools.cache
def _load(home, _mtime):
    path = os.path.join(home, 'config.toml')
    try:
        with open(path, 'rb') as f:
            raw = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f'no config.toml in {home}: {SETUP_HINT}') from None
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f'config.toml: {error}') from None
    return parse(raw, home)


def load(home=None):
    """The validated config of the home, cached per home until config.toml changes. Raises ConfigError with a fix hint."""
    home = os.path.realpath(home or HOME)
    try:
        mtime = os.stat(os.path.join(home, 'config.toml')).st_mtime_ns
    except OSError:
        mtime = None
    return _load(home, mtime)


load.cache_clear = _load.cache_clear


def dry():
    """MC_DRY=1: every outside write is refused (the shim enforces it; scripts also check it)."""
    return os.environ.get('MC_DRY') == '1' or shows_another_home()


def shows_another_home():
    """Two dispatchers on one board would undo each other's work, so a home that only links to the boards never writes."""
    return BOARDS_HOME != HOME


def dashboard_id(home=None):
    """Distinguish local installations sharing the same default port without exposing the home path."""
    return hashlib.sha256(os.fsencode(os.path.realpath(home or HOME))).hexdigest()


def dispatcher_handle():
    try:
        return open(DISPATCHER_FILE).read().strip() or None
    except FileNotFoundError:
        return None


@functools.cache
def owner_login():
    """The owner's GitHub login: config [owner].github_login, else `gh api user` once."""
    try:
        login = load().owner.get('github_login')
    except ConfigError:
        login = None
    if login:
        return login
    from lib import gh
    return gh.api('user')['login']
