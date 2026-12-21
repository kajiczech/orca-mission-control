"""Keys from the macOS login keychain for the read wrappers. A key goes from `security` into curl's stdin config:
never into argv, the environment, a file or the output."""
import json
import os

from lib import config, proc


class KeyMissing(RuntimeError):
    pass


def item(area, default):
    """The keychain item name: MC_SETTINGS key_item (an adapter call), else the area's settings in config.toml."""
    settings = json.loads(os.environ.get('MC_SETTINGS') or '{}')
    if settings.get('key_item'):
        return settings['key_item']
    try:
        handler = config.load().area(area)
    except config.ConfigError:
        handler = None
    return (handler.settings.get('key_item') if handler else None) or default


def read(name):
    result = proc.run(['security', 'find-generic-password', '-s', name, '-a', os.environ.get('USER', ''), '-w'], timeout=30)
    if result.returncode != 0 or not result.stdout.strip():
        raise KeyMissing(f'no keychain item {name}; add it with: mc-key {name}')
    return result.stdout.strip()


def _quote(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def curl(url, header, body=None):
    """curl with the header (and body) in a config on stdin. Returns the CompletedProcess."""
    lines = [f'header = {_quote(header)}']
    if body is not None:
        lines += [f'data-binary = {_quote(body)}', 'header = "Content-Type: application/json"']
    return proc.run(['curl', '-sS', '--fail-with-body', '-K', '-', url], input='\n'.join(lines) + '\n', timeout=60)
