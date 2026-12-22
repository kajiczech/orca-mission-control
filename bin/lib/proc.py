"""The one owner of child processes: always with a time limit, never blocking forever.

Commands are called by bare name through PATH, so the shim (bin/shim) sees every outside command."""
import os
import signal
import subprocess
import sys

DEFAULT_TIMEOUT_S = 30
SHIM = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'shim')


def is_shim(folder):
    """Any version's shim. After an update two can be on PATH, and each would take the other for the real tool."""
    return os.path.isfile(os.path.join(folder, '_shim.py'))


def with_shim(env=None):
    """The environment with the shim folder first on PATH, so dry mode and write kinds hold for every child."""
    env = dict(os.environ if env is None else env)
    parts = [p for p in env.get('PATH', '').split(os.pathsep) if p and not is_shim(p)]
    env['PATH'] = os.pathsep.join([SHIM, *parts])
    return env


class CommandFailed(RuntimeError):
    """A command exited non-zero, timed out, or printed output we cannot read."""


class DryRefused(CommandFailed):
    """MC_DRY=1 refuses an action that changes something outside the process."""


def run(cmd, timeout=DEFAULT_TIMEOUT_S, cwd=None, input=None, env=None):
    """subprocess.run with text output and a time limit. A timeout returns exit code 124, like timeout(1)."""
    try:
        return subprocess.run(cmd, cwd=cwd, input=input, capture_output=True, text=True, timeout=timeout,
                              env=with_shim(env))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, '', f'timed out after {timeout} s')
    except (FileNotFoundError, NotADirectoryError, PermissionError) as error:
        return subprocess.CompletedProcess(cmd, 127, '', str(error))


def check(cmd, timeout=DEFAULT_TIMEOUT_S, cwd=None, input=None, env=None):
    """run(), but raise CommandFailed on a non-zero exit. Returns stdout."""
    result = run(cmd, timeout=timeout, cwd=cwd, input=input, env=env)
    if result.returncode != 0:
        raise CommandFailed(f"{' '.join(map(str, cmd[:4]))}: exit {result.returncode}: "
                            f"{(result.stderr or result.stdout).strip()[:300]}")
    return result.stdout


def kill(pid, sig=signal.SIGTERM):
    """Signal one process by its PID (never by name). Refused under MC_DRY. False when it is already gone."""
    if os.environ.get('MC_DRY') == '1':
        raise DryRefused(f'MC_DRY=1: not sending signal {int(sig)} to pid {pid}')
    try:
        os.kill(pid, sig)
        return True
    except ProcessLookupError:
        return False


def exec_terminal(argv):
    """Replace the role launcher with the interactive agent, keeping the shim first."""
    os.execvpe(argv[0], argv, with_shim())


def exec_self(script, args):
    """Replace this process with a fresh run of the script (code reload). Does not return."""
    os.execv(sys.executable, [sys.executable, script, *args])


def passthrough(cmd, input=None):
    """Run with this process's own stdin, stdout and stderr (the shim). Returns the exit code."""
    try:
        return subprocess.run(cmd, input=input, text=input is not None).returncode
    except (FileNotFoundError, PermissionError):
        return 127
