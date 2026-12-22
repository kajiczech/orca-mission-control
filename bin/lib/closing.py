"""When an item's workspace may close. Two questions: is the item finished, and does anyone still use the workspace?
machine.safe_verdict answers the third: would any work be lost?"""
import time

from lib import machine, orca, phases

AGENT_QUIET_S = 5 * 60
SHELL_QUIET_S = 30 * 60
COMMAND = 'a command may still run in a terminal'


def finished(item, prs, branch):
    """('close', the workspace's PR or None) | ('wait', why) | (None, None) when the item is still open.

    prs: gh.pr_state of each PR on the row, None for a failed read. branch: None on a detached checkout."""
    done = item['_phase']['phase'] == 'DONE'
    if not prs and not done:
        return None, None
    if None in prs:
        return 'wait', 'GitHub read failed'
    review = str(item.get('Item')).startswith('review-')
    if not done and not review and item['_phase'].get('side') in phases.OWNER_SIDES:
        return 'wait', 'the item still waits for the owner'
    if any(pr['state'] == 'OPEN' for pr in prs):
        return ('wait', 'the item is DONE but its PR is open') if done else (None, None)
    if not done and not review and any(pr['state'] == 'CLOSED' for pr in prs):
        return 'wait', 'a PR was closed without a merge: open a new one, or set the row DONE'
    own = [pr for pr in prs if (pr['headRefName'] == branch if branch else item.get('Item') == f"review-{pr['number']}")]
    if own:
        return 'close', own[-1]
    if done:
        return 'close', None
    return 'wait', f'no PR on the row is from the workspace branch {branch}'


def quiet(at_ms, seconds):
    """An unknown time counts as now."""
    now = time.time() * 1000
    return now - (at_ms or now) >= seconds * 1000


def agent_at_work(path):
    """Why the agents hold the workspace open, or None. An idle agent does not: its chat closes with the workspace."""
    sessions = orca.workspace_agents(path)
    if any(s.get('state') != 'done' for s in sessions):
        return 'an agent works or waits for an answer'
    if not all(quiet(s.get('updatedAt'), AGENT_QUIET_S) for s in sessions):
        return 'an agent finished only minutes ago'
    if machine.agents_in(path, outside_orca=bool(sessions)):
        return 'an agent session that Orca does not list runs in it'
    if any(t.get('agentIdentity') and orca.terminal_agent_state(t) != 'done' for t in orca.terminals(path)):
        return 'a terminal agent is not known to be done'
    return None


def command_running(path):
    """Why a plain terminal holds the workspace open, or None. Stop the dev servers first: they run in terminals."""
    shells = [t for t in orca.terminals(path) if not t.get('agentIdentity')]
    if shells and all(quiet(t.get('lastOutputAt'), SHELL_QUIET_S) for t in shells):
        return None
    idle = machine.idle_shells(path)  # also sees a terminal outside Orca
    if idle is None or (shells and idle != len(shells)):
        return COMMAND
    return None
