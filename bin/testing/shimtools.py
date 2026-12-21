"""Helpers for shim tests: fake real binaries behind the shim, and a run through the shim."""
import json
import os
import stat
import sys
import tempfile

from lib import config, proc

SHIM = os.path.join(config.PLUGIN, 'bin', 'shim')
SHIMMED = ('gh', 'git', 'orca', 'curl', 'docker', 'osascript', 'security')


def fake_bin(names=SHIMMED, outputs=None):
    """A folder of fake binaries. Each appends its argv to ran.log in the folder and prints outputs[name] if given."""
    folder = tempfile.mkdtemp(prefix='mc-fake-')
    for name in names:
        out = (outputs or {}).get(name, '')
        path = os.path.join(folder, name)
        with open(path, 'w') as f:
            f.write(f'#!{sys.executable}\nimport json, os, sys\n'
                    f'open(os.path.join({folder!r}, "ran.log"), "a").write(json.dumps([{name!r}] + sys.argv[1:]) + "\\n")\n'
                    f'sys.stdout.write({out!r})\n')
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return folder


def ran(folder):
    try:
        return [json.loads(line) for line in open(os.path.join(folder, 'ran.log'))]
    except FileNotFoundError:
        return []


def shim_env(fakes, dry, home=None, log=None):
    env = dict(os.environ)
    env['PATH'] = os.pathsep.join([SHIM, fakes, '/usr/bin', '/bin'])
    env['MC_SHIM_LOG'] = log or os.path.join(fakes, 'shim.log')
    if home:
        env['MISSION_CONTROL_HOME'] = home
    if dry:
        env['MC_DRY'] = '1'
    else:
        env.pop('MC_DRY', None)
    return env


def through(argv, fakes, dry=True, input='', cwd=None, home=None):
    env = shim_env(fakes, dry, home)
    return proc.run(list(argv), env=env, input=input, cwd=cwd, timeout=60)


def log_rows(fakes):
    try:
        return [json.loads(line) for line in open(os.path.join(fakes, 'shim.log'))]
    except FileNotFoundError:
        return []
