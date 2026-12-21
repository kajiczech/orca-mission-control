"""The setup interview's answers, saved after each area in the git-ignored setup-draft.toml, so an interrupted setup
resumes. finish() writes config.toml only when the whole config validates."""
import os
import tomllib

from lib import atomic, config


def path(home):
    return os.path.join(home, 'setup-draft.toml')


def _value(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(v, list):
        return '[' + ', '.join(_value(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{_key(k)} = {_value(x)}' for k, x in v.items()) + ' }'
    raise TypeError(f'cannot write {type(v).__name__} to TOML')


def _key(k):
    return k if k.replace('_', '').replace('-', '').isalnum() else _value(k)


def _table(prefix, data, out, array=False):
    scalars = {k: v for k, v in data.items() if not isinstance(v, dict) and not (isinstance(v, list) and v and all(isinstance(x, dict) for x in v))}
    if prefix:
        out.append(f'\n[[{prefix}]]' if array else f'\n[{prefix}]')
    out += [f'{_key(k)} = {_value(v)}' for k, v in scalars.items()]
    for k, v in data.items():
        name = f'{prefix}.{_key(k)}' if prefix else _key(k)
        if isinstance(v, dict):
            _table(name, v, out)
        elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            for row in v:
                _table(name, row, out, array=True)


def dumps(data):
    out = []
    _table('', data, out)
    return '\n'.join(out).lstrip('\n') + '\n'


def resume(home):
    """The answers saved so far ({} when there is no draft)."""
    try:
        with open(path(home), 'rb') as f:
            return tomllib.load(f)
    except FileNotFoundError:
        return {}


def _write(target, text):
    atomic.write(target, text)


def save(home, area, answer):
    """Store one answer under its config key (dotted, for example `areas.tracker`), replacing an older answer."""
    draft = resume(home)
    if not draft:
        try:
            with open(os.path.join(home, 'config.toml'), 'rb') as current:
                draft = tomllib.load(current)
        except FileNotFoundError:
            pass
    node = draft
    *parents, last = area.split('.')
    for part in parents:
        node = node.setdefault(part, {})
    node[last] = answer
    _write(path(home), dumps(draft))
    return draft


def finish(home):
    """Validate the draft as a config and write config.toml atomically. Raises config.ConfigError; then nothing is written."""
    draft = {'version': 1, **resume(home)}
    text = dumps(draft)
    config.parse(tomllib.loads(text), home)
    _write(os.path.join(home, 'config.toml'), text)
    os.remove(path(home))
    return os.path.join(home, 'config.toml')
