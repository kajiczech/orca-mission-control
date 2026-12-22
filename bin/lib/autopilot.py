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

from lib import atomic, build, closing, config, cost, gh, machine, orca, phases, proc, projects, shipping, snapshot, usage, workspaces


class State:
    """Facts already acted on, the last skip reason per fact, and the usage cap flag. Written atomically."""

    def __init__(self, path=config.AUTOPILOT_STATE):
        self.path = path
        self.new = not os.path.isfile(path)
        data = atomic.read_json(path)
        self.done = data.get('done', {})
        self.skips = data.get('skips', {})
        self.cap_on = data.get('cap_on', False)
        self.pending_tells = data.get('pending_tells', [])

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
    """A review row that says APPROVED while GitHub still requires a review goes back to QUEUED."""
    duty, phase = 'repair_phases', 'QUEUED (review recheck)'
    for project, item in t.items('REVIEWS'):
        with t.attempt(duty, project, item):
            name, numbers = item.get('Item'), projects.pr_numbers(item)
            exact = item.get('Phase') == item['_phase']['unknown'] == 'APPROVED'
            if not exact or len(numbers) != 1 or name != f'review-{numbers[0]}':
                continue
            pr = t.pr(numbers[0], project)
            if not pr or not pr.get('head') or pr.get('state') != 'OPEN' or pr.get('reviewDecision') != 'REVIEW_REQUIRED':
                continue
            reason = f"GitHub requires review of #{numbers[0]} at {pr['head']}"
            if not t.apply:
                t.plan(project.id, name, duty, f'APPROVED -> {phase} ({reason})')
            elif projects.set_phase(project.path('board.md'), name, phase, expected=item):
                item.update(Phase=phase, _phase=phases.parse(phase))
                t.event(project.id, name, duty, f'APPROVED -> {phase}', reason)


# --- duty: review approved -----------------------------------------------------------------------------------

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
            downs = stacks_to_stop(stacks, item['_path'])
            planned = ([f"stop worker {w['id']}" for w in workers] + [f"stop server pid {s['pid']}" for s in servers]
                       + [f'docker compose -p {down} down' for down in downs])
            if not t.apply:
                t.plan(project.id, name, duty, '; '.join(planned) or 'nothing runs; mark done')
                continue
            results = [stop_worker(w) for w in workers] + stop_servers(servers)
            for down in downs:
                machine.compose_down(down)
                results.append(f'{down} down')
            t.mark(key)
            t.event(project.id, name, duty, 'stop worker and stack', '; '.join(results) or 'nothing was running')
            if results:
                t.tell(f'{name}: the owner approved; autopilot stopped {", ".join(results)}. Workspace, guide and shots kept.')


# --- duty: finished item -------------------------------------------------------------------------------------

def delete_review_files(project, name):
    for path in (project.path(f'plans/{name}.md'), project.path(f'screenshots/{name}')):
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.isfile(path):
            os.remove(path)


def stacks_to_stop(stacks, path):
    """Slot numbers are reused. Only the compose working directory establishes ownership."""
    return sorted({s['name'] for s in stacks if s.get('compose') and workspaces.inside(s['folder'], path)})


def close_finished(t):
    """Free the machine when an item is finished: every PR merged or closed, or phase DONE without a PR."""
    duty = 'close_finished'
    open_items = [i for _, i in t.items() if i['_phase']['phase'] != 'DONE']
    for project, item in t.items():
        with t.attempt(duty, project, item):
            name, path, numbers = item.get('Item', ''), item['_path'], projects.pr_numbers(item)
            done = item['_phase']['phase'] == 'DONE'
            if project.id == 'REVIEWS' and not path and not done and not t.snap.failed('worktrees'):
                close_review_without_workspace(t, project, item, numbers)
            if not path or not (numbers or done) or any(i['_path'] == path and i is not item for i in open_items):
                continue
            if str(item.get('Phase') or '').strip().startswith('OWNER_TRY'):
                continue  # the owner is still trying it: keep its servers and workspace
            key = f'freed:{project.repo.github}:{project.id}:{name}:{path}'
            verdict, detail = closing.finished(item, [t.pr(n, project) for n in numbers], t.snap.branch(path))
            if verdict == 'wait':
                t.skip(project.id, name, duty, key, detail)
            elif verdict == 'close':
                close_workspace(t, project, item, detail, key)


def close_review_without_workspace(t, project, item, numbers):
    prs = [t.pr(n, project) for n in numbers]
    if prs and all(pr and pr['state'] in ('MERGED', 'CLOSED') for pr in prs):
        reason = f"PR #{prs[-1]['number']} {prs[-1]['state'].lower()}"
        if not t.apply:
            t.plan(project.id, item['Item'], 'close_finished', f'{reason}: mark DONE')
        elif result := finish_review(project, item['Item'], reason):
            t.event(project.id, item['Item'], 'close_finished', 'finish the review', result)


def finish_review(project, name, reason):
    """The PR ended, so the row is DONE whatever else changed in it meanwhile. None when the board refuses."""
    if not projects.set_phase(project.path('board.md'), name, f'DONE ({reason}; autopilot cleaned)'):
        return None
    delete_review_files(project, name)
    return 'guide, screenshots deleted; row DONE'


def close_workspace(t, project, item, pr, key):
    """Close the workspace with its agent, servers and stacks. Keep it, and say why, when work could be lost."""
    duty, name, path = 'close_finished', item.get('Item', ''), item['_path']
    review = project.id == 'REVIEWS'
    done = item['_phase']['phase'] == 'DONE'

    def stays(why):
        if t.apply and t.state.skips.get(key) != why:
            t.tell(f'{name} is finished but its workspace {path} stays open: {why}. Resolve it or ask the owner; '
                   'never force the removal.')
        t.skip(project.id, name, duty, key, why)

    def held(*checks):
        verdict, why = machine.safe_verdict(path, pr, project.repo.base, done)
        if verdict != 'SAFE':
            stays(why)
            return True
        if why := next(filter(None, (check(path) for check in checks)), None):
            t.skip(project.id, name, duty, key, why)
        return bool(why)

    # Servers run in terminals, so a command counts before the stop only when it outlived the last stop.
    outlived = [closing.command_running] if t.state.skips.get(key) == closing.COMMAND else []
    if held(closing.agent_at_work, *outlived):
        return
    reads = machine_reads(t, project, item, duty, key)
    if reads is None:
        return
    servers_all, stacks = reads
    servers = machine.servers_in(path, servers_all)
    downs = stacks_to_stop(stacks, path)
    reason = f"PR #{pr['number']} {pr['state'].lower()}" if pr else 'item DONE'
    if not t.apply:
        planned = [f"stop server pid {s['pid']}" for s in servers]
        planned.extend(f"docker compose -p {d} down{' -v' if review else ''}" for d in downs)
        planned.append(f'close the workspace {path} with its idle agent and terminals')
        if review:
            planned.append(f'delete plans/{name}.md and screenshots/{name}/ and mark DONE')
        t.plan(project.id, name, duty, f"{reason}: " + '; '.join(planned))
        return
    if held(closing.agent_at_work):  # the machine reads take a while: look again before the first change
        return
    results = stop_servers(servers)
    for down in downs:
        machine.compose_down(down, volumes=review)
        results.append(f'{down} down')
    # Stopping takes minutes, and somebody can work in the folder meanwhile.
    if held(closing.agent_at_work, closing.command_running):
        if results:
            t.event(project.id, name, duty, 'stop servers', '; '.join(results))
        return
    branch = t.snap.branch(path)
    try:
        orca.worktree_rm(path)
    except orca.OrcaError as error:
        stays(f'Orca could not remove it: {str(error)[:160]}')
        return
    for _, other in t.items():
        if other['_path'] == path:
            other['_path'] = None  # gone: no later duty of this tick may look for it
    results.append('workspace closed')
    if branch:
        deleted = machine.delete_branch(branch, project.repo.checkout, pr)
        results.append(f"local branch {branch} {'deleted' if deleted else 'kept: it has a commit that is nowhere else'}")
    if review:
        results.append(finish_review(project, name, reason) or 'the board refused the DONE phase: set it by hand')
    t.event(project.id, name, duty, 'free the machine', '; '.join(results))
    t.tell(f"{name}: {reason}; autopilot freed the machine ({'; '.join(results)}).")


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
                if newer and workspaces.settled(w) and session.get('state') == 'done' \
                        and closing.quiet(session.get('updatedAt'), closing.AGENT_QUIET_S):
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


# --- duty: self-approve --------------------------------------------------------------------------------------

def label_and_queue(t):
    """(a) add the self-approve label (approval settings) when allowed and every label check holds;
    (b) queue with `gh pr merge` any PR that is approved (by the label or a person), green, threads resolved, mergeable."""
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
                report_pins(t, project, name, number, found.get('pins'))
                if found['action'] is None:
                    why = found['label_blockers'] + [f'queue: {b}' for b in found['queue_blockers']]
                    t.note(project.id, name, duty, f"#{number}: no action: {'; '.join(why)}")
                    continue
                ship(t, project, name, number, found['action'], found['facts'], found['label'])


def report_pins(t, project, name, number, pins):
    """The gate can say PASS already, so only this message makes somebody run the step again."""
    key, why = f'pins:{project.repo.github}:{number}', '; '.join(pins or ())
    if not why:
        t.state.skips.pop(key, None)
        return
    if t.apply and t.state.skips.get(key) != why:
        t.tell(f'{name} #{number} is held: {why}. Tell its item agent to run the step again as the playbook says '
               '(Pinned model), fix the findings and record the gate with bin/mc-update.')
    t.skip(project.id, name, 'label_and_queue', key, why)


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
            method = gh.merge_method(project.repo.github, project.repo.base)
            proc.check(['gh', 'pr', 'merge', str(number), '--repo', project.repo.github,
                        '--match-head-commit', facts['head'], *filter(None, [method])], timeout=120)
    except proc.CommandFailed as error:
        t.skip(project.id, name, duty, key, f'{action} failed: {str(error)[:160]}')
        return
    t.mark(key)
    t.event(project.id, name, duty, action, f"#{number} at {facts['head'][:10]}")
    t.tell(f"#{number} ({name}): " + (f'labelled {label} (CI green, REVIEW PASS on head, no blocked files)'
                                      if action == 'label' else 'queued with gh pr merge (approved, CI green, mergeable)'))


# --- duty: release tracking ----------------------------------------------------------------------------------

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


# --- duty: step budgets ------------------------------------------------------------------------------------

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
            name, key = item.get('Item'), f"budget:{project.id}/{item.get('Item')}/{step.name}/{step.budget_tokens}/{step.budget_minutes}"
            if t.is_done(key):
                continue
            if not t.apply:
                t.plan(project.id, name, duty, f"block: over budget ({found['over']})")
                continue
            blocked = f"{step.name} BLOCKED_OWNER (over budget: {found['over']})"
            if not projects.set_phase(project.path('board.md'), name, blocked, expected=item):
                t.skip(project.id, name, duty, key, 'the board row changed: look again on the next tick')
                continue
            projects.append_jsonl(project.path('needs.jsonl'), {
                'time': time.strftime('%Y-%m-%d %H:%M'), 'item': name, 'id': key,
                'ask': f"Over budget ({found['over']}). Raise the budget in config.toml, or tell the agent to stop or go on."})
            t.mark(key)
            t.event(project.id, name, duty, 'blocked', found['over'])


# --- duty: usage cap -----------------------------------------------------------------------------------------

def usage_cap(t):
    duty = 'usage_cap'
    try:
        found = usage.read()
    except orca.OrcaError as error:
        t.lines.append(f'[{duty}] skip: dispatcher screen unreadable: {str(error)[:120]}')
        return
    percent = (found or {}).get('five_hour')
    if percent is None:
        t.note(None, None, duty, 'no "5h N%" status line on the dispatcher screen')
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

DUTIES = {'repair_phases': repair_phases, 'review_approved': review_approved, 'close_finished': close_finished,
          'label_and_queue': label_and_queue, 'release': release, 'item_agent': item_agent, 'setup_tabs': setup_tabs,
          'budget': budget, 'usage_cap': usage_cap}


def send_tells(t):
    tells = t.state.pending_tells + t.tells
    if not tells:
        return
    try:
        orca.send(orca.dispatcher_target(), 'AUTOPILOT (automatic, facts): ' + ' | '.join(tells))
        t.state.pending_tells = []
    except orca.OrcaError as error:
        t.state.pending_tells = tells[-200:]
        t.lines.append(f'tell failed, kept for the next tick: {str(error)[:120]}')


def tick(apply=False, only=None):
    """Run every duty (or the named ones). Returns the lines to print. With apply=False nothing changes anywhere."""
    apply = apply and not config.dry()
    if apply:
        build.ensure()  # A broken policy must fail before any duty can act.
    state = State()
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
