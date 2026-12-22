"""Orca CLI client. Every call raises OrcaError on failure: "Orca failed" must never read as "nothing there"."""
import json
import os
import shlex
import sys

from lib import config, proc


class OrcaError(proc.CommandFailed):
    pass


class Refused(OrcaError):
    pass


def call(*args, timeout=proc.DEFAULT_TIMEOUT_S):
    name = ' '.join(args[:2])
    out = proc.run(['orca', *args, '--json'], timeout=timeout)
    if out.returncode != 0:
        raise OrcaError(f'orca {name}: exit {out.returncode}: {(out.stderr or out.stdout).strip()[:300]}')
    try:
        payload = json.loads(out.stdout)
    except json.JSONDecodeError as error:
        raise OrcaError(f'orca {name}: unreadable output: {error}') from error
    if not isinstance(payload, dict) or payload.get('error'):
        raise OrcaError(f"orca {name}: {str(payload.get('error') if isinstance(payload, dict) else payload)[:300]}")
    return payload.get('result') or {}


def worktrees():
    return call('worktree', 'list').get('worktrees', [])


def terminals(path=None):
    scope = ('--worktree', 'path:' + path) if path else ()
    result = call('terminal', 'list', *scope)
    if result.get('truncated') or not isinstance(result.get('terminals'), list):
        raise OrcaError('Incomplete Orca terminal list')
    return result['terminals']


def workers(run):
    """Request dispatch records, not the concise summaries Orca now returns by default."""
    args = ('orchestration', 'worker-list', '--run', run, '--full')
    rows, seen = [], set()
    more = ()
    while True:
        result = call(*args, *more)
        batch = result.get('workers')
        if not isinstance(batch, list) or any(not w.get('dispatchId') or not w.get('dispatchStatus') for w in batch):
            raise OrcaError('orca worker-list: missing full dispatch records')
        rows.extend(batch)
        page = result.get('page') or {}
        cursor = page.get('nextCursor')
        if not cursor and not page.get('hasMore'):
            return rows
        if not cursor or cursor in seen:
            raise OrcaError('orca worker-list: missing or repeated page cursor')
        seen.add(cursor)
        more = ('--cursor', cursor)


def tasks(run):
    return {t['id']: t for t in call('orchestration', 'task-list', '--run', run).get('tasks', [])}


def read_screen(handle):
    return (call('terminal', 'read', '--terminal', handle, '--screen').get('terminal') or {}).get('tail') or []


def start_home_terminal(role, script, *args):
    env = [f'MISSION_CONTROL_HOME={config.HOME}', f'MC_PLUGIN={config.PLUGIN}', f'MC_PYTHON={sys.executable}',
           f'MC_DRY={int(config.dry())}', 'ORCA_ENVIRONMENT=', 'ORCA_PAIRING_CODE=']
    path = os.pathsep.join([proc.SHIM, os.path.dirname(sys.executable)])
    command = 'export ' + shlex.join(env) + ' PATH=' + shlex.quote(path) + ':"$PATH" && ' + shlex.join(
        [sys.executable, f'{config.PLUGIN}/bin/{script}', *args])
    result = call('terminal', 'create', '--worktree', f'path:{config.HOME}', '--title', config.TITLES[role],
                  '--command', command)
    return (result.get('terminal') or result).get('handle')


def dispatcher_terminals():
    return [t for t in terminals(config.HOME) if t.get('title') == config.TITLES['dispatcher']
            and t.get('worktreePath') and os.path.realpath(t['worktreePath']) == os.path.realpath(config.HOME)]


def workspace_agents(path=None):
    scope = ('--worktree', 'path:' + path) if path else ()
    data = call('agent', 'list', *scope)
    if data.get('truncated') or not isinstance(data.get('agents'), list) or not all(isinstance(a, dict) for a in data['agents']):
        raise OrcaError('Incomplete Orca session list')
    return data['agents']


def read_agent(session):
    """The newest entries of an agent's conversation ({entries, state}), at most 100."""
    chat = call('agent', 'read', session, '--limit', '100')
    if not isinstance(chat.get('entries'), list) or not all(isinstance(e, dict) for e in chat['entries']):
        raise OrcaError('Unreadable Orca conversation')
    return chat


def show_workspace(path):
    """Bring a workspace forward with its latest agent. Orca has no command to select a chat tab, so for a chat (or no
    agent) open the workspace on its own current tab. Never put a plain shell in front of the agent."""
    latest = max(workspace_agents(path), key=lambda a: a.get('updatedAt') or 0, default={})
    pane = next((t['handle'] for t in terminals(path) if f"{t.get('tabId')}:{t.get('leafId')}" == latest.get('paneKey')), None)
    if pane:
        call('terminal', 'switch', '--terminal', pane)
    else:
        call('worktree', 'activate', '--worktree', f'path:{path}')


def close_tab(handle):
    return call('terminal', 'close', '--terminal', handle, '--tab')


def terminal_agent_state(term):
    """Match the exact terminal pane. A title, prompt or last line cannot identify a running agent."""
    if not all(term.get(key) for key in ('connected', 'agentIdentity', 'worktreePath', 'tabId', 'leafId')):
        return None
    agents = workspace_agents(term['worktreePath'])
    key = f"{term['tabId']}:{term['leafId']}"
    matches = [a for a in agents if a.get('kind') == 'terminal' and a.get('paneKey') == key
               and a.get('agent') == term['agentIdentity']]
    return matches[0].get('state') if len(matches) == 1 else None


def dispatcher_target():
    """Resolve the saved home dispatcher only when the agent can accept a queued prompt."""
    handle = config.dispatcher_handle()
    matches = dispatcher_terminals()
    if not handle or len(matches) != 1 or matches[0].get('handle') != handle:
        raise OrcaError('no unique dispatcher handle')
    if terminal_agent_state(matches[0]) not in ('working', 'done'):
        raise OrcaError('dispatcher unavailable or needs input')
    return handle


def agent_target(handle):
    """An agent's handle, checked before text goes to it: in a terminal whose agent exited, a shell would run the text."""
    if handle.startswith('term_'):
        term = next((t for t in terminals() if t.get('handle') == handle), None)
        if not term or terminal_agent_state(term) not in ('working', 'done'):
            raise OrcaError('no agent can take a message in this terminal')
    return handle


SENDER = '[Mission Control]'  # marks text that a script or the dispatcher types, so it is never read as the owner's words


def send(handle, text):
    """Deliver text to an agent or raise: Refused when Orca did not type it, OrcaError when the outcome is unknown.
    Resolve the handle with dispatcher_target or agent_target first."""
    result = call('terminal', 'send', '--terminal', handle, '--text', f'{SENDER} {text}', '--enter')
    if (result.get('send') or {}).get('accepted') is not True:
        raise Refused('Orca did not accept the message')


def worker_stop(dispatch):
    return call('orchestration', 'worker-stop', '--dispatch', dispatch, timeout=90)


def worker_release(dispatch):
    return call('orchestration', 'worker-release', '--dispatch', dispatch, timeout=90)


def worker_keep_open(dispatch):
    return call('orchestration', 'worker-keep-open', '--dispatch', dispatch)


def worktree_rm(path):
    """Remove the checkout and close its chats and terminals. Forced, because git refuses any worktree with a submodule:
    check machine.safe_verdict first."""
    if any(a.get('state') != 'done' for a in workspace_agents(path)):
        raise OrcaError('An agent still works in this workspace.')
    return call('worktree', 'rm', '--worktree', f'path:{path}', '--force', timeout=300)
