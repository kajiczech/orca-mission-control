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

def git_worktrees(checkout):
    """Every worktree of a repo's main checkout except the checkout itself: {path, branch}."""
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
    return [r for r in rows if os.path.realpath(r['path']) != os.path.realpath(checkout)]


def safe_verdict(path, branch, pr, base='main'):
    """('SAFE' | 'KEEP', why). SAFE: nothing uncommitted, nothing unpushed, and the PR merged or closed.

    pr: {'state', 'number', 'headRefOid'} of the branch's PR, or None."""
    if not os.path.isdir(path):
        return 'SAFE', 'folder already gone (prune)'
    status = git('status', '--porcelain', '--ignore-submodules=none', cwd=path)
    if status.returncode != 0:
        return 'KEEP', 'git status failed'
    if status.stdout.strip():
        return 'KEEP', 'uncommitted changes'
    if not branch:
        return 'KEEP', 'detached HEAD'
    tip = git('rev-parse', 'HEAD', cwd=path)
    head = tip.stdout.strip()
    if tip.returncode or not head:
        return 'KEEP', 'cannot verify HEAD'
    # A squash merge deletes the remote branch, so the PR head commit is the proof that the work was pushed.
    if pr and pr['state'] == 'MERGED' and head == pr.get('headRefOid'):
        return 'SAFE', f"PR #{pr['number']} merged (branch tip is the merged PR head)"
    ancestor = git('merge-base', '--is-ancestor', 'HEAD', f'origin/{base}', cwd=path)
    if ancestor.returncode == 0:
        return 'SAFE', f'branch is inside origin/{base}'
    if ancestor.returncode != 1:
        return 'KEEP', 'cannot verify base branch'
    unpushed = git('log', '--oneline', 'HEAD', '--not', '--remotes', cwd=path)
    if unpushed.returncode != 0:
        return 'KEEP', 'git log failed'
    if unpushed.stdout.strip():
        return 'KEEP', f'{len(unpushed.stdout.strip().splitlines())} commit(s) not on any remote'
    if pr and pr['state'] in ('MERGED', 'CLOSED'):
        return 'SAFE', f"PR #{pr['number']} {pr['state'].lower()}"
    if pr:
        return 'KEEP', f"PR #{pr['number']} open"
    return 'KEEP', 'no PR found'


def delete_branch(branch, checkout):
    return git('branch', '-D', branch, cwd=checkout)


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


def agents_in(path):
    """PIDs of Claude or Codex sessions whose working folder is inside path. Any session there, also one the
    owner started by hand, means the workspace is in use: a merged PR does not make it free."""
    listed = proc.check(['ps', '-axo', 'pid=,comm='], timeout=15)
    pids = [line.split()[0] for line in listed.splitlines()
            if len(line.split()) == 2 and os.path.basename(line.split()[1]) in AGENT_COMMANDS]
    found = []
    for pid in pids:
        out = proc.check(['lsof', '-a', '-d', 'cwd', '-p', pid, '-Fn'], timeout=15)
        folder = next((l[1:] for l in out.splitlines() if l.startswith('n')), '')
        if folder == path or folder.startswith(path.rstrip('/') + '/'):
            found.append(int(pid))
    return found

