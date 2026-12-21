"""Release control per app: what is live in production, which merged PRs wait for release, which old deploys can be
restored. Facts come from GitHub deployments and git in the repo's main checkout. The apps are the handler settings.

A production deploy job waits for an environment approval; GitHub records a deployment per waiting job. A newer
run contains everything older, so approving one run ships every PR up to its commit."""
import concurrent.futures
import dataclasses
import datetime
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), 'bin'))
from lib import atomic, gh, proc  # noqa: E402

PR_NUMBER = re.compile(r'\(#(\d+)\)\s*$')
RUN_URL = re.compile(r'/actions/runs/(\d+)/job/(\d+)')
RERUN_DAYS = 30  # GitHub refuses to re-run a run older than this
ROLLBACK_COUNT = 5
DEPLOYMENTS_READ = 40
FINAL = ('success', 'failure', 'error', 'inactive')
STATUS_TTL_S = 60
OLD_STATUS_TTL_S = 1800
COMMENT = 'Released from Mission Control'


@dataclasses.dataclass(frozen=True)
class App:
    key: str
    title: str
    environment: str
    workflow: str
    paths: tuple
    deploy_first: bool = False


class Context:
    """One repo and its releases settings: apps, migration pattern, schema path, and a cache kept in a file."""

    def __init__(self, repo, settings, cache_file=None):
        self.repo = repo['github']
        self.checkout = repo['checkout']
        self.base = repo.get('base') or 'main'
        self.apps = tuple(App(a['key'], a.get('title') or a['key'], a['environment'], a.get('workflow', ''),
                              tuple(a.get('paths') or ()), bool(a.get('deploy_first'))) for a in settings.get('apps') or [])
        self.by_key = {a.key: a for a in self.apps}
        self.schema = settings.get('schema_path') or None
        self.migration = re.compile(settings['migration_pattern']) if settings.get('migration_pattern') else None
        self.cache_file = cache_file
        self.cache = {'immutable': {}, 'status': {}}
        if cache_file and os.path.isfile(cache_file):
            try:
                self.cache = json.load(open(cache_file))
            except (OSError, ValueError):
                pass

    def save(self):
        if self.cache_file:
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            atomic.write_json(self.cache_file, self.cache)

    def path(self, rest):
        return gh.repo_path(rest, self.repo)

    def first_app(self):
        return next((a for a in self.apps if a.deploy_first), None)


# --- git in the main checkout ----------------------------------------------------------------------------------

def git(ctx, *args, timeout=30):
    return proc.check(['git', '-C', ctx.checkout, *args], timeout=timeout)


def fetch_base(ctx):
    git(ctx, 'fetch', '--quiet', 'origin', ctx.base, timeout=60)


def once(ctx, key, compute):
    """Answers about fixed commits never change: compute each one once (kept in the cache file)."""
    key = json.dumps(key)
    if key not in ctx.cache['immutable']:
        ctx.cache['immutable'][key] = compute()
    return ctx.cache['immutable'][key]


def commits(ctx, base, head, paths):
    """Squash-merged commits in base..head that touch paths, newest first, with their changed files."""
    def read():
        out = git(ctx, 'log', '--no-merges', '--first-parent', '--format=%x00%H%x1f%an%x1f%cI%x1f%s', '--name-status',
                  f'{base}..{head}', '--', *paths)
        found = []
        for chunk in out.split('\x00')[1:]:
            head_line, *rest = chunk.strip('\n').split('\n')
            sha, author, when, subject = head_line.split('\x1f')
            files = [line.split('\t') for line in rest if '\t' in line]
            number = PR_NUMBER.search(subject)
            found.append({'sha': sha, 'author': author, 'merged': when, 'title': PR_NUMBER.sub('', subject).strip(),
                          'number': int(number.group(1)) if number else None,
                          'migrations': [f[-1] for f in files if f[0] == 'A' and ctx.migration and ctx.migration.match(f[-1])],
                          'schema': bool(ctx.schema) and any(f[-1] == ctx.schema for f in files)})
        return found
    return once(ctx, ['log', base, head, list(paths)], read) if head != f'origin/{ctx.base}' else read()


def schema_blob(ctx, sha):
    return once(ctx, ['schema', sha], lambda: git(ctx, 'rev-parse', f'{sha}:{ctx.schema}').strip())


def subject(ctx, sha):
    return once(ctx, ['subject', sha], lambda: git(ctx, 'log', '-1', '--format=%s', sha).strip())


def base_order(ctx):
    """Position of each recent base-branch commit, 0 = newest. The base is linear (squash merges)."""
    return {sha: i for i, sha in enumerate(git(ctx, 'rev-list', '--first-parent', '-n', '3000', f'origin/{ctx.base}').split())}


# --- GitHub ----------------------------------------------------------------------------------------------------

def status_ttl(created):
    """Old deploys that still wait were replaced by newer ones and rarely change: read them seldom."""
    age = time.time() - datetime.datetime.fromisoformat(created.replace('Z', '+00:00')).timestamp()
    return STATUS_TTL_S if age < 3 * 3600 else OLD_STATUS_TTL_S


def read_status(ctx, deployment_id, created):
    """A deployment's newest state, when it went live (if ever) and its job link. GitHub marks an earlier
    success `inactive` once a newer deploy succeeds, so the success time comes from the status history."""
    cached = ctx.cache['status'].get(str(deployment_id))
    if cached and (cached[1]['state'] in FINAL or time.time() - cached[0] < status_ttl(created)):
        return cached[1]
    rows = gh.api(ctx.path(f'deployments/{deployment_id}/statuses?per_page=5'), timeout=20) or []
    status = {'state': rows[0]['state'] if rows else 'unknown', 'at': rows[0]['created_at'] if rows else '',
              'live_at': next((r['created_at'] for r in rows if r['state'] == 'success'), None),
              'log': next((r['log_url'] for r in rows if r.get('log_url')), '')}
    ctx.cache['status'][str(deployment_id)] = (time.time(), status)
    return status


def deployments(ctx, app, pool):
    """The app's production deployments, newest first, with their latest status."""
    listed = gh.api(ctx.path(f'deployments?environment={app.environment}&per_page={DEPLOYMENTS_READ}'), timeout=30)
    rows = []
    for item, status in zip(listed, pool.map(lambda d: read_status(ctx, d['id'], d['created_at']), listed)):
        match = RUN_URL.search(status['log'])
        rows.append({'id': item['id'], 'sha': item['sha'], 'created': item['created_at'], 'state': status['state'],
                     'at': status['at'] or item['created_at'], 'live_at': status['live_at'],
                     'run_id': int(match.group(1)) if match else None, 'job_id': int(match.group(2)) if match else None})
    return rows


def run_created(ctx, run_id):
    return once(ctx, ['run', run_id], lambda: gh.api(ctx.path(f'actions/runs/{run_id}'))['created_at'])


def run_url(ctx, run_id):
    return f'https://github.com/{ctx.repo}/actions/runs/{run_id}'


# --- the pure decisions ----------------------------------------------------------------------------------------

def live_and_history(rows):
    """Successful deploys, newest success first, one per commit. A re-run or a late approval can make an old
    deployment the newest success, so the success time orders them, not the deployment time."""
    done, seen = [], set()
    for row in sorted((r for r in rows if r['live_at']), key=lambda r: r['live_at'], reverse=True):
        if row['sha'] not in seen:
            seen.add(row['sha'])
            done.append(row)
    return done


def waiting_runs(rows, live_sha, order):
    """Deploys waiting for approval on a commit newer than live, newest commit first. Older ones are stale."""
    live_at = order.get(live_sha, len(order))
    runs = {}
    for row in rows:
        if row['state'] == 'waiting' and row['run_id'] and order.get(row['sha'], live_at) < live_at:
            runs.setdefault(row['sha'], row)
    return sorted(runs.values(), key=lambda r: order[r['sha']])


def assign_runs(ctx, prs, waiting, order):
    """For each unreleased PR (newest first): the newest waiting run that contains it and no newer PR."""
    for i, pr in enumerate(prs):
        at = order.get(pr['sha'])
        newer = order.get(prs[i - 1]['sha']) if i else -1
        fits = [w for w in waiting if at is not None and newer < order[w['sha']] <= at]
        pr['run'] = {'run_id': fits[0]['run_id'], 'sha': fits[0]['sha'], 'url': run_url(ctx, fits[0]['run_id'])} if fits else None
        if at is None:
            pr['no_run'] = 'commit not found on the base branch'
        elif not fits and any(order[w['sha']] <= at for w in waiting):
            pr['no_run'] = 'no run waits on exactly this point; a newer button also ships it'
        elif not fits:
            pr['no_run'] = 'no deploy run waits for approval with this commit yet (still building, failed or skipped)'
    return prs


def needs_first(prs, first_pending, order):
    """PRs built after a schema change of the deploy-first app that is not live yet: that app must ship first."""
    for pr in prs:
        at = order.get(pr['sha'], -1)
        pr['deploy_first'] = [c['number'] or c['sha'][:10] for c in first_pending if order.get(c['sha'], -1) >= at]
    return prs


def can_rerun(created, now=None):
    started = datetime.datetime.fromisoformat(created.replace('Z', '+00:00')).timestamp()
    return (now or time.time()) - started < RERUN_DAYS * 86400 - 3600  # an hour of margin: the click comes later


def rollback_warnings(ctx, app, target, live, lives):
    """Warnings for a rollback from live to target. lives = {app key: live sha}."""
    warnings = []
    first = ctx.first_app()
    if app.deploy_first:
        added = [m for c in commits(ctx, target, live, app.paths) for m in c['migrations']]
        if added:
            warnings.append('Crosses DB migrations (the database stays migrated; old code must cope): ' + ', '.join(added))
        if ctx.schema and schema_blob(ctx, target) != schema_blob(ctx, live):
            for other in ctx.apps:
                if not other.deploy_first and lives.get(other.key) and schema_blob(ctx, lives[other.key]) != schema_blob(ctx, target):
                    warnings.append(f'Crosses an API schema change: the live {other.title} expects the newer API')
    elif ctx.schema and first and lives.get(first.key) and schema_blob(ctx, target) != schema_blob(ctx, live) \
            and schema_blob(ctx, target) != schema_blob(ctx, lives[first.key]):
        warnings.append(f'Crosses an API schema change: this build expects an older API than the live {first.title}')
    return warnings


# --- one app ---------------------------------------------------------------------------------------------------

def pr_link(ctx, number):
    return f'https://github.com/{ctx.repo}/pull/{number}' if number else None


def app_state(ctx, app, rows, order, lives, first_pending):
    done = live_and_history(rows)
    if not done:
        return {'key': app.key, 'name': app.title, 'environment': app.environment, 'error': 'no successful deploy found'}
    live = done[0]
    prs = commits(ctx, live['sha'], f'origin/{ctx.base}', app.paths)
    waiting = waiting_runs(rows, live['sha'], order)
    assign_runs(ctx, prs, waiting, order)
    if not app.deploy_first:
        needs_first(prs, first_pending, order)
    for pr in prs:
        pr['url'] = pr_link(ctx, pr['number'])
    live_subject = subject(ctx, live['sha'])
    number = PR_NUMBER.search(live_subject)
    latest = waiting[0] if waiting else None
    deploying = [r for r in rows if r['state'] in ('queued', 'in_progress', 'pending') and r['at'] > live['live_at']]
    # One row per live deploy, newest first. "Roll back this" removes that deploy and every newer one by
    # re-running the deploy just before it (the target).
    history = []
    for row, target in zip(done[:ROLLBACK_COUNT], done[1:ROLLBACK_COUNT + 1]):
        created = run_created(ctx, target['run_id']) if target['run_id'] else None
        title = subject(ctx, row['sha'])
        found = PR_NUMBER.search(title)
        removed = commits(ctx, target['sha'], live['sha'], app.paths)
        history.append({'sha': row['sha'], 'at': row['live_at'], 'url': run_url(ctx, row['run_id']) if row['run_id'] else None,
                        'title': PR_NUMBER.sub('', title).strip(), 'number': int(found.group(1)) if found else None,
                        'run_id': target['run_id'], 'job_id': target['job_id'], 'target_sha': target['sha'],
                        'removes': [{'number': c['number'], 'title': c['title']} for c in removed],
                        'can_rerun': bool(created and target['job_id'] and can_rerun(created)),
                        'warnings': rollback_warnings(ctx, app, target['sha'], live['sha'], lives)})
    return {
        'key': app.key, 'name': app.title, 'environment': app.environment, 'deploy_first': app.deploy_first,
        'live': {'sha': live['sha'], 'at': live['live_at'], 'url': run_url(ctx, live['run_id']) if live['run_id'] else None,
                 'title': PR_NUMBER.sub('', live_subject).strip(), 'number': int(number.group(1)) if number else None},
        'deploying': [{'sha': r['sha'], 'url': run_url(ctx, r['run_id'])} for r in deploying if r['run_id']],
        'latest': {'run_id': latest['run_id'], 'sha': latest['sha'], 'url': run_url(ctx, latest['run_id'])} if latest else None,
        'latest_ships': [pr['sha'] for pr in prs if latest and order.get(pr['sha'], -1) >= order[latest['sha']]],
        'prs': prs, 'history': history,
    }


def status(ctx):
    """The Releases tab of one repo: one entry per app, deploy-first apps first. Errors go into the entries."""
    errors = []
    try:
        fetch_base(ctx)
    except proc.CommandFailed as error:
        errors.append(f'fetch: {error}')  # an older base branch is still useful
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        rows = {app.key: deployments(ctx, app, pool) for app in ctx.apps}
        restorable = {r['run_id'] for app in ctx.apps for r in live_and_history(rows[app.key])[1:ROLLBACK_COUNT + 1]}
        list(pool.map(lambda run: run_created(ctx, run), restorable - {None}))
    order = base_order(ctx)
    lives = {app.key: (live_and_history(rows[app.key]) or [{}])[0].get('sha') for app in ctx.apps}
    first = ctx.first_app()
    first_pending = commits(ctx, lives[first.key], f'origin/{ctx.base}', (ctx.schema,)) \
        if first and ctx.schema and lives.get(first.key) else []
    out = []
    for app in sorted(ctx.apps, key=lambda a: not a.deploy_first):
        try:
            out.append(app_state(ctx, app, rows[app.key], order, lives, first_pending))
        except (proc.CommandFailed, KeyError, ValueError) as error:
            out.append({'key': app.key, 'name': app.title, 'environment': app.environment, 'error': str(error)[:300]})
    if errors and out:
        out[0]['warning'] = '; '.join(errors)[:300]
    return out


# --- actions ---------------------------------------------------------------------------------------------------

def approve(ctx, key, run_id):
    """Approve the app's environment on a waiting run. Returns (ok, message)."""
    app = ctx.by_key[key]
    pending = gh.api(ctx.path(f'actions/runs/{run_id}/pending_deployments'))
    entry = next((p for p in pending or [] if p['environment']['name'] == app.environment), None)
    if not entry:
        return False, f'Run {run_id} no longer waits for {app.environment}.'
    if not entry.get('current_user_can_approve'):
        return False, f'Your GitHub user cannot approve {app.environment}.'
    result = proc.run(['gh', 'api', '-X', 'POST', ctx.path(f'actions/runs/{run_id}/pending_deployments'),
                       '-F', f"environment_ids[]={entry['environment']['id']}", '-f', 'state=approved',
                       '-f', f'comment={COMMENT}'], timeout=60)
    if result.returncode != 0:
        return False, 'Failed: ' + (result.stderr or result.stdout).strip()[:300]
    return True, f'Approved {app.environment} on run {run_id}. The deploy starts now.'


def rerun(ctx, key, run_id, job_id):
    """Re-run the old deploy job only: a full re-run would also redeploy the run's other apps."""
    app = ctx.by_key[key]
    result = proc.run(['gh', 'run', 'rerun', str(run_id), '--job', str(job_id), '--repo', ctx.repo], timeout=60)
    if result.returncode != 0:
        return False, 'Failed: ' + (result.stderr or result.stdout).strip()[:300]
    return True, f'Re-run started for {app.environment}. It now waits for your approval like any deploy.'
