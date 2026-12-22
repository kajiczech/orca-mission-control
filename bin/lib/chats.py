"""What the owner says directly to an item's agent, kept in the home until the dispatcher has it.

The dispatcher sees only what reaches it. An owner who opens an item's chat and types there changes the work without
it, so the waiter and the watchdog read those chats and queue the owner's words and the agent's answer.
A message can reach the dispatcher twice. It is lost only when nothing reads the chat for the length of one Orca read
(its newest 100 entries)."""
import contextlib
import fcntl
import hashlib
import itertools
import os
import re
import time

from lib import atomic, config, orca, phases, projects, workspaces

ANSWER_CHARS = 3000
FORGET_AFTER_MS = 30 * 86400 * 1000

# Orca, Claude Code, autopilot and the watchdog also write into a chat as its user.
MACHINE = re.compile(r'\s*(?:' + re.escape(orca.SENDER) + r'|──── From: |You are working inside Orca, a multi-agent IDE|(?:AUTOPILOT|WATCHDOG) \(automatic|'
                     r'<(?:task-notification|system-reminder|command-|local-command-)|'
                     r'This session is being continued from|\[Request interrupted)')


def path():
    return os.path.join(config.HOME, '.cache', 'owner-chats.json')


@contextlib.contextmanager
def _inbox():
    """The saved state under a lock. It is written back only when the block ends without an error."""
    os.makedirs(os.path.dirname(path()), mode=0o700, exist_ok=True)
    with open(path() + '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = {'chats': None, 'unread': [], **atomic.read_json(path())}
        yield state
        atomic.write_json(path(), state)


def _from_owner(entry):
    text = entry.get('text') or ''
    return entry.get('role') == 'user' and bool(text.strip()) and not MACHINE.match(text)


def owner_messages(entries):
    """The owner's messages, oldest first. A terminal transcript can hold one message twice in a row."""
    return [entry['text'] for before, entry in zip([None, *entries], entries) if _from_owner(entry) and entry != before]


def answer(entries):
    """The agent's last words after the owner's last message."""
    text = ''
    for entry in entries:
        if _from_owner(entry):
            text = ''
        elif entry.get('role') == 'assistant' and entry.get('text'):
            text = entry['text']
    return text[-ANSWER_CHARS:]


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def unseen(said, before):
    """The messages after the ones already read. Orca gives no message ids and returns a sliding window, so the end of
    the old list is lined up with the start of the new one. After a rewind only the start of both is the same."""
    now = [_digest(text) for text in said]
    slid = next(n for n in range(min(len(now), len(before)), -1, -1) if before[len(before) - n:] == now[:n])
    same = len(list(itertools.takewhile(lambda pair: pair[0] == pair[1], zip(before, now))))
    return said[max(slid, same):]


def _items_by_workspace():
    rows = workspaces.orca_rows(orca.worktrees())
    found = {}
    for project in projects.active_projects():
        for item in project.board.items:
            if (where := workspaces.workspace_path(projects.workspace_cell(item), rows)):
                done = phases.parse(item.get('Phase'))['phase'] == 'DONE'
                found.setdefault(where, []).append({'project': project.id, 'item': item.get('Item'), 'done': done})
    return found


def _about(rows, title):
    """The items a chat can be about: the one its title names, else the open ones of its workspace, else all of them."""
    named = [r for r in rows if r['item'] and (title or '').casefold().startswith(r['item'].casefold() + ':')]
    chosen = named or [r for r in rows if not r['done']] or rows
    return [{'project': r['project'], 'item': r['item']} for r in chosen]


def refresh():
    """Read every changed chat in an item's workspace and queue what the owner said and what the agent answered.
    The very first refresh of a home only learns what was said before. Returns the chats that Orca could not read."""
    failed = []
    agents = [a for a in orca.workspace_agents() if a.get('orcaSessionId') and a.get('hostId', 'local') == 'local']
    items = _items_by_workspace()
    with _inbox() as inbox:
        learn, chats = inbox['chats'] is None, inbox['chats'] or {}
        for agent in agents:
            key, where = agent['orcaSessionId'], (agent.get('worktreeId') or '').split('::', 1)[-1]
            old = chats.get(key, {})
            if where not in items or old.get('stamp') == [agent.get('updatedAt'), agent.get('state')]:
                continue
            try:
                chat = orca.read_agent(key)
            except orca.OrcaError:
                failed.append(key)
                continue  # the stamp stays old, so the next refresh reads this chat again
            said = owner_messages(chat['entries'])
            new = [] if learn else unseen(said, old.get('said', []))
            open_turn = bool(new or old.get('open_turn'))
            working = (chat.get('state') or agent.get('state')) in ('working', 'waiting')  # waiting: for a permission
            if new or (open_turn and not working):
                inbox['unread'].append({'about': _about(items[where], agent.get('title')), 'workspace': where, 'chat': key,
                                        'owner': new, 'answer': None if working else answer(chat['entries'])})
            chats[key] = {'stamp': [agent.get('updatedAt'), agent.get('state')], 'said': [_digest(t) for t in said],
                          'open_turn': open_turn and working}
        oldest = time.time() * 1000 - FORGET_AFTER_MS
        listed = {agent['orcaSessionId'] for agent in agents}
        inbox['chats'] = {k: c for k, c in chats.items() if k in listed or (c['stamp'][0] or 0) > oldest}
    return failed


def unread():
    with _inbox() as inbox:
        return inbox['unread']


def delivered(messages):
    """Drop what the dispatcher received. Anything queued meanwhile stays."""
    with _inbox() as inbox:
        inbox['unread'] = inbox['unread'][len(messages):]
