"""The mechanical duties the dispatcher used to forget. The watchdog runs tick(apply=True) every 3 minutes.

Each duty reads facts, decides, and (with apply) acts once per fact: done facts are kept in autopilot.json.
Every action appends one line to projects/<P>/events.jsonl; what the dispatcher must know goes to it in one message.
A failed Orca, GitHub or machine read skips the duty for that item on this tick; it is never read as "nothing there"."""
from contextlib import contextmanager
import json
import os
import re
import shutil
import time

from lib import atomic, build, config, cost, gh, machine, orca, phases, proc, projects, shipping, snapshot, usage, workspaces


class State:
    """Facts already acted on, the last skip reason per fact, and the usage cap flag. Written atomically."""

    def __init__(self, path=config.AUTOPILOT_STATE):
        self.path = path
        self.new = not os.path.isfile(path)
        try:
            data = json.load(open(path))
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        self.done = data.get('done', {})
        self.skips = data.get('skips', {})
        self.cap_on = data.get('cap_on', False)
        self.pending_tells = data.get('pending_tells', [])

    def scope_marks(self, repos):
        """Preserve existing single-repo installations without guessing across repositories."""
        if len(repos) != 1:
            return
        repo = repos[0].github
        for key in list(self.done):
            action, _, rest = key.partition(':')
            if action in ('label', 'merge', 'released', 'deploywait', 'deployfail') and rest.split(':')[0].isdigit():
                self.done.setdefault(f'{action}:{repo}:{rest}', self.done.pop(key))

    def save(self):
        data = {'done': self.done, 'skips': self.skips, 'cap_on': self.cap_on, 'pending_tells': self.pending_tells,
                'checked': time.strftime('%Y-%m-%d %H:%M')}
        atomic.write_json(self.path, data, indent=1)


class Tick:
    def __init__(self, apply, state, snap):
        self.apply, self.state, self.snap = apply and not config.dry(), state, snap
        self.lines, self.tells = [], []
        self._prs = {}

    # --- recording -------------------------------------------------------------------------------------------

    def event(self, project, item, duty, action, result):
        line = f'[{duty}] {project or "-"}/{item or "-"}: {action} -> {result}'
        self.lines.append(line)
        if self.apply:
            folder = f'{config.PROJECTS}/{project}' if project else config.PROJECTS
            projects.append_jsonl(f'{folder}/events.jsonl', {'time': time.strftime('%Y-%m-%d %H:%M'), 'item': item,
                                                              'duty': duty, 'action': action, 'result': result})

    def plan(self, project, item, duty, action):
        self.lines.append(f'[{duty}] {project or "-"}/{item or "-"}: WOULD {action}')

    def note(self, project, item, duty, text):
        """A dry-run explanation; not recorded."""
        if not self.apply:
            self.lines.append(f'[{duty}] {project or "-"}/{item or "-"}: {text}')

    def skip(self, project, item, duty, key, reason):
        """Why a fact is not acted on. Recorded once per new reason, so a waiting fact does not flood the log."""
        if not self.apply:
            self.lines.append(f'[{duty}] {project or "-"}/{item or "-"}: skip: {reason}')
        elif self.state.skips.get(key) != reason:
            self.state.skips[key] = reason
            self.event(project, item, duty, 'skip', reason)

    def is_done(self, key):
        return key in self.state.done

    def mark(self, key):
        self.state.done[key] = time.strftime('%Y-%m-%d %H:%M')
        self.state.skips.pop(key, None)
        if self.apply:
            self.state.save()

    def tell(self, text):
        self.tells.append(text)

    # --- shared reads ----------------------------------------------------------------------------------------

    def pr(self, number, project):
        key = (project.repo.github, number)
        if key not in self._prs:
            try:
                self._prs[key] = gh.pr_state(number, project.repo.github)
            except gh.GhError:
                self._prs[key] = None
        return self._prs[key]

    @contextmanager
    def attempt(self, duty, project, item):
        """One unavailable workspace must not hold up unrelated items."""
        try:
            yield
        except (proc.CommandFailed, OSError) as error:
            self.lines.append(f"[{duty}] {project.id}/{item.get('Item')}: skipped: {str(error)[:200]}")

    def items(self, project_id=None):
        for project in self.snap.projects:
            if project_id is None or project.id == project_id:
                for item in project.board.items:
                    yield project, item


# --- helpers ---------------------------------------------------------------------------------------------------

def review_slot(item):
    """The REVIEWS port slot of a board row: `slot N`, or a reserved port 92N0-92N9."""
    cell = item.get('Ports', '')
    found = re.search(r'slot\s*(\d)', cell, re.I) or re.search(r'\b92(\d)\d\b', cell)
    return int(found.group(1)) if found else None


def row_dispatch_ids(item):
    return set(re.findall(r'\bctx_[0-9a-f]+\b', item.get('Workers (dispatch ids)', '')))


def item_workers(t, project, item):
    path = item['_path']
    named = row_dispatch_ids(item)
    return [w for w in t.snap.workers.get(project.id, [])
            if (path and workspaces.inside(w['path'], path)) or w['id'] in named]


def all_workers(t):
    """Workers of every project: one can run under another project's run."""
    return [w for rows in t.snap.workers.values() for w in rows]


def stop_worker(w):
    """worker-stop for a running dispatch, worker-release for a finished one kept live; then prove the exit."""
    if workspaces.running(w):
        orca.worker_stop(w['id'])
    else:
        orca.worker_release(w['id'])
    after = next((r for r in orca.workers(w['run']) if r['dispatchId'] == w['id']), None)
    record = workspaces.worker_record(after, {}, w['run']) if after else None
    proven = record is None or record['live'] == 'exited' or record['release'] == 'released'
    return f"{w['id']} {'exited' if proven else 'stop sent, exit not proven'}"


def stop_servers(servers):
    return [f"pid {s['pid']} ({','.join(s['ports'])}) {machine.stop_server(s)}" for s in servers]


def machine_reads(t, project, item, duty, key):
    """Dev servers and Docker stacks, or None (and a skip) when the machine cannot be read."""
    try:
        return machine.listening_servers(), machine.docker_stacks()
    except (proc.CommandFailed, json.JSONDecodeError) as error:
        t.skip(project.id, item.get('Item'), duty, key, f'machine read failed: {str(error)[:120]}')
        return None


def repair_phases(t):
    """Repair only exact, unambiguous board states. Never infer an approval or readiness for owner testing."""
    for project, item in t.items():
        with t.attempt('repair_phases', project, item):
            name, old = item.get('Item'), item.get('Phase')
            if not name or item['_phase']['unknown'] != old:
                continue
            if old == 'PARKED':
                phase, reason = 'PAUSED', 'preserve the existing pause'
            elif old == 'APPROVED' and project.id == 'REVIEWS':
                numbers = projects.pr_numbers(item)
                if len(numbers) != 1 or name != f'review-{numbers[0]}':
                    continue
                pr = t.pr(numbers[0], project)
                if not pr or not pr.get('head') or pr.get('state') != 'OPEN' or pr.get('reviewDecision') != 'REVIEW_REQUIRED':
                    continue
                phase, reason = 'QUEUED (review recheck)', f"GitHub requires review of #{numbers[0]} at {pr['head']}"
            else:
                continue
            change = f'{old} -> {phase}'
            if not t.apply:
                t.plan(project.id, name, 'repair_phases', f'{change} ({reason})')
            elif projects.set_phase(project.path('board.md'), name, phase, expected=item):
                item.update(Phase=phase, _phase=phases.parse(phase))
                t.event(project.id, name, 'repair_phases', change, reason)


# --- duty 1: review approved -----------------------------------------------------------------------------------

def review_approved(t):
    """REVIEWS: when the owner's latest review on the PR is APPROVED, stop its worker and stack; keep the files."""
    duty = 'review_approved'
    if not any(True for _ in t.items('REVIEWS')):
        t.note('REVIEWS', None, duty, 'no review items on the board')
    for project, item in t.items('REVIEWS'):
        with t.attempt('review_approved', project, item):
            name = item.get('Item', '')
            found = re.fullmatch(r'review-(\d+)', name)
            if not found or item['_phase']['phase'] == 'DONE':
                continue
            try:
                review = gh.latest_owner_review(int(found.group(1)), project.repo.github)
            except gh.GhError as error:
                t.skip(project.id, name, duty, f'review:{project.repo.github}:{name}', f'GitHub read failed: {str(error)[:120]}')
                continue
            if not review or review.get('state') != 'APPROVED':
                t.note(project.id, name, duty, f"owner review: {review.get('state') if review else 'none'}; nothing to do")
                continue
            key = f"review-approved:{project.repo.github}:{name}:{review['id']}"
            if t.is_done(key) or t.is_done(f"review-approved:{name}:{review['id']}"):
                continue
            if t.snap.failed('worktrees', 'workers:'):
                t.skip(project.id, name, duty, key, 'Orca read failed')
                continue
            reads = machine_reads(t, project, item, duty, key)
            if reads is None:
                continue
            servers_all, stacks = reads
            workers = [w for w in item_workers(t, project, item) if workspaces.running(w) or (w['retained'] and w['live'] == 'live')]
            servers = machine.servers_in(item['_path'], servers_all) if item['_path'] else []
            slot = review_slot(item)
            stack = f'review{slot}' if slot is not None else None
            if stack not in stacks_to_stop(stacks, item['_path']):
                stack = None
            planned = ([f"stop worker {w['id']}" for w in workers] + [f"stop server pid {s['pid']}" for s in servers]
                       + ([f'docker compose -p {stack} down'] if stack else []))
            if not t.apply:
                t.plan(project.id, name, duty, '; '.join(planned) or 'nothing runs; mark done')
                continue
            results = [stop_worker(w) for w in workers] + stop_servers(servers)
            if stack:
                machine.compose_down(stack)
                results.append(f'{stack} down')
            t.mark(key)
            t.event(project.id, name, duty, 'stop worker and stack', '; '.join(results) or 'nothing was running')
            if results:
                t.tell(f'{name}: the owner approved; autopilot stopped {", ".join(results)}. Workspace, guide and shots kept.')


# --- duty 2: PR merged or closed -------------------------------------------------------------------------------

def delete_review_files(project, name):
    for path in (project.path(f'plans/{name}.md'), project.path(f'screenshots/{name}')):
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.isfile(path):
            os.remove(path)


def select_cleanup(numbers, states, path, branch, busy):
    """Decide for one item: ('free', pr) | ('wait', why) | ('gone', why) | (None, None) when a PR is still open.

    states: pr_state per number (None = read failed). busy: ids of workers still running in the workspace."""
    if any(s is None for s in states):
        return 'wait', 'GitHub read failed'
    if not numbers or any(s['state'] not in ('MERGED', 'CLOSED') for s in states):
        return None, None
    if not path:
        return 'gone', 'PR merged or closed; no Orca workspace left (bin/cleanup handles other worktrees)'
    if busy:
        return 'wait', f"worker {', '.join(busy)} still runs there"
    own = [{**s, 'number': n} for n, s in zip(numbers, states) if s.get('headRefName') == branch]
    if not own:
        return 'wait', f'no PR on the row is from the workspace branch {branch}'
    return 'free', own[-1]


def stacks_to_stop(stacks, path):
    """Slot numbers are reused. Only the compose working directory establishes ownership."""
    return sorted({s['name'] for s in stacks if s.get('compose') and workspaces.inside(s['folder'], path)})


def pr_closed(t):
    """Any project: when every PR of an item is merged or closed, free the machine (servers, stacks, workspace)."""
    duty = 'pr_closed'
    for project, item in t.items():
        with t.attempt('pr_closed', project, item):
            name, path = item.get('Item', ''), item['_path']
            numbers = projects.pr_numbers(item)
            key = f'freed:{project.repo.github}:{project.id}:{name}:{path}'
            if not numbers or t.is_done(key):
                continue
            if str(item.get('Phase') or '').strip().startswith('OWNER_TRY'):
                continue  # the owner is still trying it: keep its servers and workspace
            if path and t.snap.failed('worktrees', 'workers:'):
                t.skip(project.id, name, duty, key, 'Orca read failed')
                continue
            busy = [w['id'] for w in item_workers(t, project, item) if workspaces.running(w)] if path else []
            verdict, detail = select_cleanup(numbers, [t.pr(n, project) for n in numbers], path, t.snap.branch(path), busy)
            if verdict == 'gone':
                t.note(project.id, name, duty, detail)
            elif verdict == 'wait':
                t.skip(project.id, name, duty, key, detail)
            elif verdict == 'free':
                free_item(t, project, item, detail, key)


IDLE_AGENT_S = 30 * 60


def terminal_idle(term, now_ms):
    """A known agent must have finished its turn. Unknown shells require a full quiet period."""
    quiet_ms = now_ms - (term.get('lastOutputAt') or now_ms)
    if term.get('agentIdentity'):
        return quiet_ms >= 120_000 and orca.terminal_agent_state(term) == 'done'
    return quiet_ms >= IDLE_AGENT_S * 1000


def agents_idle(path, now_ms=None, chats=()):
    """True when every Orca terminal of the workspace is idle: a merged item's agent is then done.
    With no terminal and no chat, an agent process there is not Orca's: not idle."""
    now_ms = now_ms or time.time() * 1000
    terms = [x for x in orca.terminals() if workspaces.inside(x.get('worktreePath') or '', path)]
    return bool(terms or chats) and all(terminal_idle(x, now_ms) for x in terms)


def finished_chats(t, path, sessions):
    """Dispatch ids that close every chat of the workspace, or None when a chat works or is not ours to close."""
    workers = workspaces.open_workers(all_workers(t), path, sessions, [])
    ours = {s['orcaSessionId']: w['id'] for w, s in workers if workspaces.settled(w)}
    chats = [s for s in sessions if s.get('kind') != 'terminal']
    quiet = all(time.time() * 1000 - (s.get('updatedAt') or 0) >= 120_000 for s in chats)
    if not quiet or any(s.get('orcaSessionId') not in ours for s in chats):
        return None
    return [ours[s['orcaSessionId']] for s in chats]


def free_item(t, project, item, pr, key):
    duty, name, path = 'pr_closed', item.get('Item', ''), item['_path']
    branch = t.snap.branch(path)
    review = project.id == 'REVIEWS'
    if not branch or not os.path.isdir(path):
        t.skip(project.id, name, duty, key, 'workspace or branch missing')
        return
    if review and name != f"review-{pr['number']}":
        t.skip(project.id, name, duty, key, 'review row does not match the closed PR')
        return
    verdict, why = machine.safe_verdict(path, branch, pr, project.repo.base)
    if verdict != 'SAFE':
        t.skip(project.id, name, duty, key, f'worktree kept: {why}')
        return
    sessions = orca.workspace_agents(path)
    chats = finished_chats(t, path, sessions)
    if chats is None or any(a.get('state') != 'done' for a in sessions):
        t.skip(project.id, name, duty, key, 'worktree kept: an Orca session still owns this workspace')
        return
    close_idle = bool(sessions or machine.agents_in(path))
    if close_idle and not agents_idle(path, chats=chats):
        t.skip(project.id, name, duty, key, 'worktree kept: an agent session still works in it')
        return
    reads = machine_reads(t, project, item, duty, key)
    if reads is None:
        return
    servers_all, stacks = reads
    servers = machine.servers_in(path, servers_all)
    downs = stacks_to_stop(stacks, path)
    if not t.apply:
        planned = ['close the idle agent and terminals'] if close_idle else []
        planned.extend(f"stop server pid {s['pid']}" for s in servers)
        planned.extend(f"docker compose -p {d} down{' -v' if review else ''}" for d in downs)
        planned.extend([f'orca worktree rm {path}', f'git branch -D {branch}'])
        if review:
            planned.append(f'delete plans/{name}.md and screenshots/{name}/ and mark DONE')
        t.plan(project.id, name, duty, f"PR {pr['state'].lower()}: " + '; '.join(planned))
        return
    results = []
    if close_idle:
        for dispatch in chats:
            orca.worker_release(dispatch)
        orca.terminals_close(path)
        time.sleep(3)
        results.append('idle agent and terminals closed')
    # Recheck after slow machine reads and terminal shutdown, before touching services or data.
    if orca.workspace_agents(path) or machine.agents_in(path):
        t.skip(project.id, name, duty, key, 'worktree kept: an agent still owns the workspace')
        return
    verdict, why = machine.safe_verdict(path, branch, pr, project.repo.base)
    if verdict != 'SAFE':
        t.skip(project.id, name, duty, key, f'worktree kept: {why}')
        return
    results.extend(stop_servers(servers))
    for down in downs:
        machine.compose_down(down, volumes=review)
        results.append(f'{down} down')
    orca.worktree_rm(path)
    results.append('workspace removed')
    if branch and machine.delete_branch(branch, project.repo.checkout).returncode == 0:
        results.append(f'branch {branch} deleted')
    if review:
        if not projects.set_phase(project.path('board.md'), name, f"DONE (PR {pr['state'].lower()}; autopilot cleaned)", expected=item):
            t.skip(project.id, name, duty, key, 'review row changed, kept guide and screenshots')
            return
        delete_review_files(project, name)
        results.append('guide, screenshots deleted; row DONE')
    t.mark(key)
    t.event(project.id, name, duty, 'free the machine', '; '.join(results))
    t.tell(f"{name}: PR {pr['state'].lower()}; autopilot freed the machine ({'; '.join(results)}).")


# --- duty: one open agent per item -----------------------------------------------------------------------------

def item_agent(t):
    """Keep the item's latest agent open until its workspace goes. Orca closes a finished worker after 2 minutes unless
    it is kept. A kept worker is the item's agent; a newer kept one replaces it, and the finished older one closes.
    A worker that is not kept beside a kept one is a helper: Orca closes it."""
    duty = 'item_agent'
    items = [(p, i) for p, i in t.items() if i['_path'] and i['_phase']['phase'] != 'DONE']
    paths = [i['_path'] for _, i in items]
    for project, item in items:
        with t.attempt(duty, project, item):
            path, name = item['_path'], item.get('Item')
            if paths.count(path) > 1 or t.snap.failed('workers:'):
                continue
            records = all_workers(t)
            if not any(w['owned'] and workspaces.inside(w['path'], path) for w in records):
                continue
            workers = workspaces.open_workers(records, path, orca.workspace_agents(path), orca.terminals(path))
            kept = [(w, s) for w, s in workers if w['release'] == 'retained']
            if workers and not kept:
                act_once(t, project, name, duty, workers[0][0], 'keep the agent open', orca.worker_keep_open)
            for n, (w, session) in enumerate(kept):
                # Orca lists a run's workers newest first. Across runs the order is unknown: close nothing.
                # A session given a later step is in the list twice: its newest entry decides.
                before = kept[:n]
                newer = any(k['run'] == w['run'] for k, _ in before) and all(s is not session for _, s in before)
                if newer and workspaces.settled(w) and session.get('state') == 'done':
                    act_once(t, project, name, duty, w, 'close the replaced agent', orca.worker_release)


def act_once(t, project, name, duty, worker, action, call):
    key = f"{duty}:{action}:{worker['id']}"
    if t.is_done(key):
        return
    if not t.apply:
        t.plan(project.id, name, duty, f"{action} ({worker['id']})")
        return
    call(worker['id'])
    t.mark(key)
    t.event(project.id, name, duty, action, worker['id'])


# --- duty: finished setup tabs ----------------------------------------------------------------------------------

SETUP_QUIET_S = 120


def setup_tabs(t):
    """Once per workspace: close the finished Setup tab and the untouched first shell, so the agent's tab is in front.
    A shell with output, a running command or an agent stays, and so does every tab opened later."""
    duty = 'setup_tabs'
    for project, item in t.items():
        with t.attempt(duty, project, item):
            path = item['_path']
            key = f'setup-tabs:{path}'
            if not path or item['_phase']['phase'] == 'DONE' or t.is_done(key) or not orca.workspace_agents(path):
                continue
            shells = [x for x in orca.terminals(path) if not x.get('agentIdentity')]
            close = [x for x in shells if x.get('title') == 'Setup' or blank(x)]
            quiet = all(time.time() * 1000 - (x.get('lastOutputAt') or 0) >= SETUP_QUIET_S * 1000 for x in close)
            if close and (not quiet or machine.idle_shells(path) != len(shells)):
                t.note(project.id, item.get('Item'), duty, 'setup or another command still runs')
                continue
            if not t.apply:
                if close:
                    t.plan(project.id, item.get('Item'), duty, f'close {len(close)} finished setup tab(s)')
                continue
            for shell in close:
                orca.close_tab(shell['handle'])
            t.mark(key)
            if close:
                t.event(project.id, item.get('Item'), duty, 'close finished setup tabs', f'{len(close)} closed')


def blank(term):
    """Only a prompt on the screen: nobody has used this shell."""
    return sum(bool(line.strip()) for line in orca.read_screen(term['handle'])) <= 1


# --- duty 3: self-approve --------------------------------------------------------------------------------------

def label_and_queue(t):
    """(a) add the self-approve label (approval settings) when allowed and every label check holds;
    (b) queue with `gh pr merge` any PR that is approved (label, human or DevOps), green, threads resolved, mergeable."""
    duty = 'label_and_queue'
    for project, item in t.items():
        with t.attempt('label_and_queue', project, item):
            name = item.get('Item', '')
            if project.id == 'REVIEWS':
                continue
            for number in projects.pr_numbers(item):
                pr = t.pr(number, project)
                if not pr or pr['state'] != 'OPEN':
                    continue
                found = shipping.ship_status(project, item, number, fresh=True)
                if found['action'] is None:
                    why = found['label_blockers'] + [f'queue: {b}' for b in found['queue_blockers']]
                    t.note(project.id, name, duty, f"#{number}: no action: {'; '.join(why)}")
                    continue
                ship(t, project, name, number, found['action'], found['facts'], found['label'])


def ship(t, project, name, number, action, facts, label):
    duty = 'label_and_queue'
    if action not in ('label', 'merge') or not facts.get('head'):
        raise ValueError('Expected an explicit shipping action and head')
    key = f"{action}:{project.repo.github}:{number}:{facts['head']}"
    if t.is_done(key):
        return
    if not t.apply:
        t.plan(project.id, name, duty, f"#{number}: " + (f'gh pr edit --add-label {label}' if action == 'label'
                                                          else 'gh pr merge'))
        return
    try:
        if action == 'label':
            proc.check(['gh', 'pr', 'edit', str(number), '--repo', project.repo.github, '--add-label', label], timeout=120)
        else:
            proc.check(['gh', 'pr', 'merge', str(number), '--repo', project.repo.github,
                        '--match-head-commit', facts['head']], timeout=120)
    except proc.CommandFailed as error:
        t.skip(project.id, name, duty, key, f'{action} failed: {str(error)[:160]}')
        return
    t.mark(key)
    t.event(project.id, name, duty, action, f"#{number} at {facts['head'][:10]}")
    t.tell(f"#{number} ({name}): " + (f'labelled {label} (CI green, REVIEW PASS on head, no blocked files)'
                                      if action == 'label' else 'queued with gh pr merge (approved, CI green, mergeable)'))


# --- duty 4: release tracking ----------------------------------------------------------------------------------

def release(t):
    """Merged PRs: a deploy waiting for approval or failed goes to Needs you; a full release is told once."""
    for project, item in t.items():
        with t.attempt('release', project, item):
            name = item.get('Item', '')
            for number in projects.pr_numbers(item):
                if t.is_done(f'released:{project.repo.github}:{number}'):
                    continue
                pr = t.pr(number, project)
                if not pr or pr['state'] != 'MERGED':
                    continue
                found = gh.release_state(pr, shipping.release_settings(project.repo_id), project.repo.base)
                report_release(t, project, name, number, found)


def report_release(t, project, name, number, found):
    duty, state, run = 'release', found['state'], found.get('run_id')
    if state in ('releasing', 'unknown'):
        t.note(project.id, name, duty, f'#{number}: {state}')
        return
    key = {'released': f'released:{project.repo.github}:{number}',
           'failed': f'deployfail:{project.repo.github}:{number}:{run}',
           'approval': f'deploywait:{project.repo.github}:{number}:{run}'}[state]
    if t.is_done(key):
        return
    if not t.apply:
        t.plan(project.id, name, duty, f"#{number} {state}: " + {
            'released': f'tell the dispatcher "{name} released"', 'failed': 'Needs-you entry + tell the dispatcher',
            'approval': 'Needs-you entry "Approve the prod deploy"'}[state] + f" ({found['url']})")
        return
    t.mark(key)
    if state == 'released' and t.state.new:
        return  # the first run only learns what was already released
    t.event(project.id, name, duty, state, found['url'])
    if state == 'released':
        t.tell(f'{name} released (#{number}).')
    elif state == 'failed':
        t.tell(f"{name}: the deploy of #{number} FAILED: {found['url']}")


# --- duty 5: step budgets ------------------------------------------------------------------------------------

def budget(t):
    """An item over the token or time budget of its current step stops: side state BLOCKED_OWNER and one ask."""
    duty, cfg = 'budget', config.load()
    for project, item in t.items():
        with t.attempt('budget', project, item):
            parsed = item.get('_phase') or {}
            step = cfg.step(parsed.get('phase') or '')
            if not step or parsed.get('side') or not (step.budget_tokens or step.budget_minutes):
                continue
            found = cost.item(project.id, item, step)
            if not found or not found['over']:
                continue
            name, key = item.get('Item'), f"budget:{project.id}/{item.get('Item')}/{step.name}"
            if t.is_done(key):
                continue
            if not t.apply:
                t.plan(project.id, name, duty, f"block: over budget ({found['over']})")
                continue
            projects.set_phase(project.path('board.md'), name, f"{step.name} BLOCKED_OWNER (over budget: {found['over']})")
            projects.append_jsonl(project.path('needs.jsonl'), {
                'time': time.strftime('%Y-%m-%d %H:%M'), 'item': name, 'id': key,
                'ask': f"Over budget ({found['over']}). Raise the budget in config.toml, or tell the agent to stop or go on."})
            t.mark(key)
            t.event(project.id, name, duty, 'blocked', found['over'])


# --- duty 6: usage cap -----------------------------------------------------------------------------------------

def usage_cap(t):
    duty = 'usage_cap'
    try:
        found = usage.read()
    except orca.OrcaError as error:
        t.lines.append(f'[{duty}] skip: dispatcher screen unreadable: {str(error)[:120]}')
        return
    percent = (found or {}).get('five_hour')
    if percent is None:
        t.lines.append(f'[{duty}] skip: no "5h N%" status line on the dispatcher screen')
        return
    cap = usage.cap_state(percent, t.state.cap_on)
    if cap == t.state.cap_on:
        t.note(None, None, duty, f"5h {percent}%: cap {'on' if cap else 'off'}, no change")
        return
    text = (f'usage cap: stop starting work (5h {percent}%)' if cap
            else f'usage below {usage.CAP_OFF}% (5h {percent}%): the cap is off; you may start work again')
    if not t.apply:
        t.plan(None, None, duty, f'tell the dispatcher "{text}"')
        return
    t.state.cap_on = cap
    t.event(None, None, duty, 'cap on' if cap else 'cap off', f'5h {percent}%')
    t.tell(text)


# --- tick ------------------------------------------------------------------------------------------------------

DUTIES = {'repair_phases': repair_phases, 'review_approved': review_approved, 'pr_closed': pr_closed,
          'label_and_queue': label_and_queue, 'release': release, 'item_agent': item_agent, 'setup_tabs': setup_tabs,
          'budget': budget, 'usage_cap': usage_cap}


def send_tells(t):
    tells = t.state.pending_tells + t.tells
    if not tells:
        return
    try:
        result = orca.send(orca.dispatcher_target(), 'AUTOPILOT (automatic, facts): ' + ' | '.join(tells))
        if not result.get('accepted'):
            raise orca.OrcaError('dispatcher input acceptance unconfirmed')
        t.state.pending_tells = []
    except orca.OrcaError as error:
        t.state.pending_tells = tells[-20:]
        t.lines.append(f'tell failed, kept for the next tick: {str(error)[:120]}')


def tick(apply=False, only=None):
    """Run every duty (or the named ones). Returns the lines to print. With apply=False nothing changes anywhere."""
    apply = apply and not config.dry()
    if apply:
        build.ensure()  # A broken policy must fail before any duty can act.
    state = State()
    state.scope_marks(config.load().repos)
    t = Tick(apply, state, snapshot.Snapshot())
    for source, error in t.snap.errors.items():
        t.lines.append(f'read failed: {source}: {error[:120]}')
    for name in only or DUTIES:
        try:
            DUTIES[name](t)
        except (proc.CommandFailed, OSError) as error:
            t.lines.append(f'[{name}] stopped this tick: {str(error)[:200]}')
    if t.tells and not apply:
        t.lines.append('WOULD tell the dispatcher: AUTOPILOT: ' + ' | '.join(t.tells))
    if apply:
        send_tells(t)
        state.save()
    return t.lines
