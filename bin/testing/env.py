"""Test isolation. Every test package calls install() at import, before it imports lib.

It gives the run a temp Mission Control home with a neutral config, a temp user home (so `~` and the default
home never reach the real ones), the shim folder first on PATH, and a shim log in the temp folder."""
import os
import shutil
import sys
import tempfile

BIN = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHIM = os.path.join(BIN, 'shim')


def install():
    if os.environ.get('MC_TEST_ROOT') and os.path.isdir(os.environ['MC_TEST_ROOT']):
        _path()
        return os.environ['MC_TEST_ROOT']
    if 'lib.config' in sys.modules:
        raise RuntimeError('env.install() must run before lib is imported')
    root = os.path.realpath(tempfile.mkdtemp(prefix='mc-test-'))
    user, home = os.path.join(root, 'user'), os.path.join(root, 'home')
    os.makedirs(user)
    os.makedirs(home)
    shutil.copy(os.path.join(os.path.dirname(os.path.realpath(__file__)), 'home_config.toml'),
                os.path.join(home, 'config.toml'))
    os.environ.update({
        'MC_TEST_ROOT': root, 'HOME': user, 'MISSION_CONTROL_HOME': home, 'MC_SHIM_LOG': os.path.join(root, 'shim.log'),
        'GIT_AUTHOR_NAME': 'Test', 'GIT_AUTHOR_EMAIL': 'test@example.com',
        'MC_PYTHON': sys.executable, 'GIT_COMMITTER_NAME': 'Test', 'GIT_COMMITTER_EMAIL': 'test@example.com', 'GIT_CONFIG_NOSYSTEM': '1',
    })
    os.environ.pop('MC_DRY', None)
    _path()
    return root


def _path():
    parts = [p for p in os.environ.get('PATH', '').split(os.pathsep) if p != SHIM]
    os.environ['PATH'] = os.pathsep.join([SHIM] + parts)
    if BIN not in sys.path:
        sys.path.insert(0, BIN)
