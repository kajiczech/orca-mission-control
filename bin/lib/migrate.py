"""config.toml format migrations (the file format only, never data). MIGRATIONS[n] turns the text of a version n file
into the text of a version n+1 file. `mc-doctor --migrate` shows the diff and writes only after a yes."""
import difflib
import os
import shutil
import tomllib

from lib import atomic, config

CURRENT = 1
MIGRATIONS = {}  # from_version -> function(text) -> text; none yet: version 1 is the first format


class MigrateError(ValueError):
    pass


def version_of(text):
    try:
        return int(tomllib.loads(text).get('version', 0))
    except (tomllib.TOMLDecodeError, TypeError, ValueError) as error:
        raise MigrateError(f'config.toml cannot be read: {error}') from None


def problem(text):
    """None when the file is at the current version, else (message, fix)."""
    found = version_of(text)
    if found > CURRENT:
        return (f'config version {found} is newer than this Mission Control (version {CURRENT})',
                'update the Mission Control plugin, or restore config.toml.bak')
    if found < CURRENT:
        return f'config version {found}, this Mission Control reads version {CURRENT}', 'run mc-doctor --migrate'
    return None


def migrated(text):
    """The text at the current version. Raises MigrateError for a newer file or a missing migration step."""
    found = version_of(text)
    if found > CURRENT:
        raise MigrateError(problem(text)[0])
    while found < CURRENT:
        if found not in MIGRATIONS:
            raise MigrateError(f'no migration from config version {found}')
        text = MIGRATIONS[found](text)
        if version_of(text) != found + 1:
            raise MigrateError(f'the migration from version {found} did not set version = {found + 1}')
        found += 1
    return text


def run(home, yes=False, ask=input, out=print):
    """Show the diff and write after a yes, keeping config.toml.bak. 0 done or nothing to do, 1 not written, 2 refused."""
    path = os.path.join(home, 'config.toml')
    old = open(path, encoding='utf-8').read()
    try:
        new = migrated(old)
    except MigrateError as error:
        out(f'mc-doctor --migrate: {error}\n')
        return 2
    if new == old:
        out(f'config.toml is at version {CURRENT}: nothing to migrate\n')
        return 0
    out(''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), 'config.toml', 'config.toml (migrated)')))
    if not yes and (ask('Write this change? [y/N] ') or '').strip().lower() not in ('y', 'yes'):
        out('not written\n')
        return 1
    shutil.copyfile(path, path + '.bak')
    atomic.write(path, new)
    config.load.cache_clear()
    out(f'written; the old file is config.toml.bak (version {CURRENT} now)\n')
    return 0
