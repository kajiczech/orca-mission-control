"""The phase table, built from the workflow steps in config.toml. Board Phase cells are prose
("SHEPHERD (ready, CI green)"); parse() finds the phase in them."""
import re

from lib import config

SIDE = ['SIGNOFF_OWNER', 'BLOCKED_OWNER', 'BLOCKED_APPROVAL', 'FAILED', 'QUEUED', 'PAUSED', 'READY']
OWNER_SIDES = {'SIGNOFF_OWNER', 'BLOCKED_OWNER', 'READY'}
_FIRST_WORD = re.compile(r'^\s*([A-Z][A-Z0-9_]{2,})(?![A-Za-z0-9_])')


class Table:
    def __init__(self, cfg):
        steps = cfg.steps_on()
        self.order = [s.name for s in steps]
        self.drivers = {s.name: s.driver for s in steps}
        given = {k.upper(): v.upper() for k, v in (cfg.phases.get('aliases') or {}).items()}
        self.aliases = {k: v for k, v in given.items() if v in self.order}
        self.side_aliases = {k: v for k, v in given.items() if v in SIDE}
        self.side = re.compile(r'(?<![A-Z0-9_])(' + '|'.join(map(re.escape, SIDE + list(self.side_aliases))) + r')(?![A-Z0-9_])')
        self.worker = {s.name for s in steps if s.driver == 'WORKER'}
        self.owner = {s.name for s in steps if s.driver == 'OWNER'}
        names = sorted(set(self.order) | set(self.aliases), key=len, reverse=True)
        self.word = re.compile(r'(?<![A-Z0-9_])(' + '|'.join(map(re.escape, names)) + r')(?![A-Z0-9_])')

    def canonical(self, name):
        name = (name or '').upper()
        return self.aliases.get(name, name if name in self.order else None)


_TABLES = {}


def current():
    cfg = config.load()
    found = _TABLES.get(id(cfg))
    if found is None or found[0] is not cfg:
        found = _TABLES[id(cfg)] = (cfg, Table(cfg))
    return found[1]


def __getattr__(name):
    if name == 'ORDER':
        return current().order
    if name == 'WORKER_PHASES':
        return current().worker
    if name == 'OWNER_PHASES':
        return current().owner
    if name == 'ALIASES':
        return current().aliases
    raise AttributeError(name)


def canonical(name):
    return current().canonical(name)


def parse(text):
    """{'phase', 'index' (place in the order or -1), 'side', 'unknown'}.

    The first phase word in the cell wins. Upper case only: prose such as "ready" or "plan" is not a phase.
    A cell that starts with an upper-case word that is no phase, alias or side state keeps that word in
    'unknown' (self-check flags it); such an item is never DONE."""
    t = current()
    text = str(text or '')
    side = t.side.search(text)
    word = t.word.search(text)
    phase = t.canonical(word.group(1)) if word else None
    first = _FIRST_WORD.match(text)
    unknown = None
    if first and not t.canonical(first.group(1)) and not t.side.fullmatch(first.group(1)):
        unknown, phase = first.group(1), None
    side = t.side_aliases.get(side.group(1), side.group(1)) if side else None
    return {'phase': phase, 'index': t.order.index(phase) if phase else -1, 'side': side,
            'unknown': unknown}


def needs_owner(parsed):
    return parsed['side'] in OWNER_SIDES or (parsed['phase'] in current().owner and not parsed['side'])


def table():
    """The table as the dashboard page reads it (/api `phase_table`)."""
    t = current()
    return {'order': t.order, 'side': SIDE, 'aliases': t.aliases, 'side_aliases': t.side_aliases,
            'steps': [{'name': n, 'driver': t.drivers[n]} for n in t.order]}
