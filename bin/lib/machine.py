"""The local machine: git worktrees and their SAFE check, local dev servers, Docker compose stacks."""
import json
import os
import re
import time

from lib import config, proc, workspaces

DEV_SERVER = re.compile(r'manage\.py (runserver|run_huey|rqworker)|vite|metro|expo start|jest|next (dev|start)|webpack|'
                        r'celery|dramatiq|uvicorn|gunicorn|nx (run|serve)|pnpm .*(start|dev|serve)|react-native start|storybook')
STALE_AFTER_S = 6 * 3600


def git(*args, cwd, timeout=60):
    return proc.run(['git', *args], cwd=cwd, timeout=timeout)


# --- worktrees -------------------------------------------------------------------------------------------------

def git_worktrees(checkout, others_only=True):
    """Every worktree of a repo except the given checkout: {path, branch, locked}."""
    rows, row = [], {}
    for line in proc.check(['git', 'worktree', 'list', '--porcelain'], cwd=checkout).splitlines() + ['']:
        if not line:
            if row:
                rows.append(row)
            row = {}
        elif line.startswith('worktree '):
            row['path'] = line[9:]
        elif line.startswith('branch '):
            row['branch'] = line[7:].removeprefix('refs/heads/')
        elif line == 'detached':
            row['branch'] = None
        elif line.split()[0] == 'locked':
            row['locked'] = True
    return [r for r in rows if not others_only or os.path.realpath(r['path']) != os.path.realpath(checkout)]


def safe_verdict(path, pr, base='main', done=False):
    """('SAFE' | 'KEEP', why). SAFE: removing the worktree loses no work. Ignored files do not count as work.

    pr: {'state', 'number', 'headRefOid'} of the worktree's PR, or None. done: the item ended, a PR is not required."""
    if not os.path.isdir(path):
        return 'SAFE', 'folder already gone (prune)'
    if not os.path.isfile(os.path.join(path, '.git')):
        return 'KEEP', 'not a linked worktree'
    status = git('status', '--porcelain', '--untracked-files=normal', '--ignore-submodules=none', cwd=path)
    if status.returncode != 0:
        return 'KEEP', 'git status failed'
    if status.stdout.strip():
        return 'KEEP', 'uncommitted changes'
    if why := _worktree_hold(path) or _submodule_work(path):
        return 'KEEP', why
    ended = pr and pr['state'] in ('MERGED', 'CLOSED')
    if ended and _inside_pr(path, pr):
        return 'SAFE', f"PR #{pr['number']} {pr['state'].lower()} and holds every commit"
    ancestor = git('merge-base', '--is-ancestor', 'HEAD', f'origin/{base}', cwd=path)
    if ancestor.returncode == 0:
        return 'SAFE', f'no commit outside origin/{base}'
    if ancestor.returncode != 1:
        return 'KEEP', 'cannot verify base branch'
    unpushed = git('log', '--oneline', 'HEAD', '--not', '--remotes', cwd=path)
    if unpushed.returncode != 0:
        return 'KEEP', 'git log failed'
    if unpushed.stdout.strip():
        return 'KEEP', f'{len(unpushed.stdout.strip().splitlines())} commit(s) not on any remote'
    if ended:
        return 'SAFE', f"PR #{pr['number']} {pr['state'].lower()}"
    if pr:
        return 'KEEP', f"PR #{pr['number']} open"
    return ('SAFE', 'every commit is pushed') if done else ('KEEP', 'no PR found')


def _worktree_hold(path):
    """Why git itself holds the folder: somebody locked it, or another worktree lives inside it (often in an ignored folder)."""
    here = os.path.realpath(path)
    try:
        every = git_worktrees(path, others_only=False)
    except proc.CommandFailed:
        return 'cannot list the worktrees'
    for row in every:
        other = os.path.realpath(row['path'])
        if other == here and row.get('locked'):
            return 'the worktree is locked'
        if other != here and workspaces.inside(other, here) and os.path.isdir(other):
            return f'another worktree is inside it: {os.path.relpath(other, here)}'
    return None


def _submodule_work(path):
    """Why a submodule holds the worktree, or None. Each worktree has its own copy, with its branches and stashes."""
    listed = git('ls-files', '--stage', '-z', cwd=path)
    if listed.returncode != 0:
        return 'cannot list the submodules'
    for line in listed.stdout.split('\0'):
        folder = os.path.join(path, line.partition('\t')[2])
        if not line.startswith('160000 ') or not os.path.exists(os.path.join(folder, '.git')):
            continue
        local = git('log', '--oneline', '--branches', 'HEAD', '--not', '--remotes', cwd=folder)
        stash = git('rev-parse', '--verify', '--quiet', 'refs/stash', cwd=folder)
        if local.returncode != 0 or local.stdout.strip() or stash.returncode == 0:
            return f'submodule {os.path.basename(folder)} may hold work that is on no remote'
        if why := _submodule_work(folder):
            return why
    return None


def _inside_pr(path, pr, commit='HEAD'):
    """GitHub keeps a PR's head commit after its branch is deleted, so it proves that the work was pushed."""
    def check():
        return git('merge-base', '--is-ancestor', commit, pr['headRefOid'], cwd=path).returncode
    code = check()
    if code not in (0, 1) and git('fetch', '--quiet', 'origin', f"pull/{pr['number']}/head", cwd=path).returncode == 0:
        code = check()
    return code == 0


def delete_branch(branch, checkout, pr=None):
    """True when the branch is gone. It stays when it has a commit that is neither on a remote nor in its ended PR: the
    folder can be missing, or have moved to another branch, so safe_verdict did not see this commit."""
    ref = f'refs/heads/{branch}'
    local = git('log', '--oneline', ref, '--not', '--remotes', cwd=checkout)
    pushed = local.returncode == 0 and not local.stdout.strip()
    if not pushed and not (pr and _inside_pr(checkout, pr, ref)):
        return False
    return git('branch', '-D', branch, cwd=checkout).returncode == 0


# --- dev servers -----------------------------------------------------------------------------------------------

def _seconds(etime):
    days, _, rest = etime.rpartition('-')
    seconds = 0
    for part in rest.split(':'):
        seconds = seconds * 60 + int(part or 0)
    return seconds + int(days or 0) * 86400


def listening_servers():
    """Local dev servers (by DEV_SERVER) that listen on a TCP port: pid, ports, age, cwd, command, parent."""
    out = proc.check(['lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-a', '-u', os.environ.get('USER', ''), '-Fpn'])
    ports, pid = {}, None
    for line in out.splitlines():
        if line.startswith('p'):
            pid = int(line[1:])
        elif line.startswith('n') and pid:
            ports.setdefault(pid, set()).add(line.rsplit(':', 1)[-1])
    servers = []
    for pid, found in ports.items():
        command = proc.run(['ps', '-o', 'command=', '-p', str(pid)]).stdout.strip()
        if not DEV_SERVER.search(command) or f'{config.PLUGIN}/bin/' in command:
            continue
        age = proc.run(['ps', '-o', 'etime=', '-p', str(pid)]).stdout.strip()
        cwd = next((line[1:] for line in proc.run(['lsof', '-a', '-p', str(pid), '-d', 'cwd', '-Fn']).stdout.splitlines()
                    if line.startswith('n')), '')
        parent = proc.run(['ps', '-o', 'ppid=', '-p', str(pid)]).stdout.strip()
        servers.append({'pid': pid, 'ports': sorted(found, key=lambda x: int(x) if x.isdigit() else 0),
                        'age_s': _seconds(age) if age else 0, 'cwd': cwd, 'command': command,
                        'ppid': int(parent) if parent.isdigit() else 0})
    return servers


def server_verdict(server, protected):
    cwd = server['cwd']
    if '/.orca/recovery/' in cwd or not os.path.isdir(cwd):
        return 'STALE', 'folder gone or an Orca recovery copy'
    if any(workspaces.inside(cwd, p) for p in protected):
        return 'KEEP', 'worktree has a running worker or a test phase'
    if server['age_s'] < STALE_AFTER_S:
        return 'KEEP', 'started less than 6 h ago'
    return 'STALE', f"running {server['age_s'] // 3600} h, no running worker there"


def servers_in(folder, servers):
    return [s for s in servers if workspaces.inside(s['cwd'], folder)]


def stop_server(server):
    """SIGTERM by PID (never pkill), also the dev-server parent that would start it again."""
    targets = [server['pid']]
    parent = proc.run(['ps', '-o', 'command=', '-p', str(server['ppid'])]).stdout.strip() if server['ppid'] > 1 else ''
    if parent and DEV_SERVER.search(parent):
        targets.append(server['ppid'])
    for pid in targets:
        proc.kill(pid)
    time.sleep(2)
    alive = [pid for pid in targets if proc.run(['ps', '-p', str(pid)]).returncode == 0]
    return 'stopped' if not alive else f'still running: {alive}'


# --- docker ----------------------------------------------------------------------------------------------------

def docker_stacks():
    """Running containers grouped by compose project: name, count, ports, age, working dir."""
    out = proc.run(['docker', 'ps', '--format', '{{json .}}'], timeout=8)
    if out.returncode != 0:
        raise proc.CommandFailed(f'docker ps: exit {out.returncode}: {out.stderr.strip()[:200]}')
    stacks = {}
    for line in out.stdout.splitlines():
        c = json.loads(line)
        labels = dict(kv.split('=', 1) for kv in c.get('Labels', '').split(',') if '=' in kv)
        key = labels.get('com.docker.compose.project') or c.get('Image', '').split('/')[-1].split(':')[0]
        stack = stacks.setdefault(key, {'kind': 'docker', 'name': key, 'count': 0, 'ports': [], 'age': c.get('RunningFor'),
                                        'folder': labels.get('com.docker.compose.project.working_dir', ''),
                                        'compose': 'com.docker.compose.project' in labels})
        stack['count'] += 1
        stack['ports'] += sorted({m for m in re.findall(r':(\d+)->', c.get('Ports', ''))})
    return sorted(stacks.values(), key=lambda s: -s['count'])


def compose_down(project, volumes=False):
    return proc.check(['docker', 'compose', '-p', project, 'down'] + (['-v'] if volumes else []), timeout=180)


AGENT_COMMANDS = ('claude', 'codex')
SHELLS = ('zsh', 'bash', 'sh', 'fish')


def idle_shells(path):
    """How many terminals in this folder hold only a shell at its prompt, or None when any other one runs something.
    Terminals of agents are left out. A shell that moved to another folder is not counted, so compare with Orca's list."""
    ttys = {}
    for line in proc.check(['ps', '-axo', 'pid=,tty=,comm='], timeout=15).splitlines():
        pid, tty, command = line.split(None, 2)
        if tty != '??' and os.path.basename(command) != 'login':  # macOS wraps each terminal shell in login
            ttys.setdefault(tty, []).append((pid, os.path.basename(command).lstrip('-')))
    pids = ','.join(pid for rows in ttys.values() for pid, _ in rows)
    if not pids:
        return 0
    # lsof exits 1 when one process ended meanwhile; a missing folder only makes the count smaller.
    folders, pid = {}, None
    for line in proc.run(['lsof', '-a', '-d', 'cwd', '-p', pids, '-Fn'], timeout=15).stdout.splitlines():
        if line.startswith('p'):
            pid = line[1:]
        elif line.startswith('n'):
            folders[pid] = line[1:]
    count = 0
    for rows in ttys.values():
        if not any(workspaces.inside(folders.get(pid, ''), path) for pid, _ in rows) \
                or any(name in AGENT_COMMANDS for _, name in rows):
            continue
        if len(rows) > 1 or rows[0][1] not in SHELLS:
            return None
        count += 1
    return count


def agents_in(path, outside_orca=False):
    """PIDs of Claude or Codex sessions whose working folder is inside path, also those started by hand.
    outside_orca leaves out the ones that Orca runs."""
    processes = {}
    for line in proc.check(['ps', '-axo', 'pid=,ppid=,comm='], timeout=15).splitlines():
        pid, parent, command = line.split(None, 2)
        processes[pid] = parent, command

    def from_orca(pid):
        while pid in processes:
            pid, command = processes[pid]
            if os.path.basename(command) == 'orca-provider-exec' or '/orca/daemon-host/' in command:
                return True
        return False

    pids = [pid for pid, (_, command) in processes.items() if os.path.basename(command) in AGENT_COMMANDS
            and not (outside_orca and from_orca(pid))]
    found = []
    for pid in pids:
        out = proc.check(['lsof', '-a', '-d', 'cwd', '-p', pid, '-Fn'], timeout=15)
        folder = next((l[1:] for l in out.splitlines() if l.startswith('n')), '')
        if folder == path or folder.startswith(path.rstrip('/') + '/'):
            found.append(int(pid))
    return found

