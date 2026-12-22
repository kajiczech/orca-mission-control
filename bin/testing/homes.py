"""Homes and scripts for tests. Import it after env.install()."""
import importlib.machinery
import importlib.util
import os
import tempfile

from lib import config

with open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml'), encoding='utf-8') as _file:
    BASE = _file.read()


def make_home(extra='', base=BASE):
    """A temp home with the neutral config plus `extra`."""
    home = os.path.realpath(tempfile.mkdtemp(prefix='mc-home-'))
    with open(os.path.join(home, 'config.toml'), 'w', encoding='utf-8') as f:
        f.write(base + extra)
    return home


def load_script(name):
    """A script of bin/ as a module (the scripts have no .py ending)."""
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(config.PLUGIN, 'bin', name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module
