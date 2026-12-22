"""GitHub reads through the gh CLI. Every call raises GhError on failure; callers decide what a failure means."""
import base64
import functools
from datetime import datetime, timedelta
import json
import re
import time

from lib import config, proc


class GhError(proc.CommandFailed):
    pass


def _json(cmd, timeout):
    out = proc.run(cmd, timeout=timeout)
    if out.returncode != 0:
        raise GhError(f"{' '.join(cmd[:3])}: exit {out.returncode}: {(out.stderr or out.stdout).strip()[:300]}")
    try:
        return json.loads(out.stdout or 'null')
    except json.JSONDecodeError as error:
        raise GhError(f"{' '.join(cmd[:3])}: unreadable output: {error}") from error


def api(path, paginate=False, timeout=proc.DEFAULT_TIMEOUT_S):
    cmd = ['gh', 'api', path] + (['--paginate', '--slurp'] if paginate else [])
    data = _json(cmd, timeout)
    if paginate:
        return [row for page in data for row in (page if isinstance(page, list) else [page])]
    return data


def graphql(query, timeout=proc.DEFAULT_TIMEOUT_S, **variables):
    """Strings go as -f (never typed), numbers and booleans as -F."""
    cmd = ['gh', 'api', 'graphql', '-f', f'query={query}']
    for key, value in variables.items():
        cmd += ['-f' if isinstance(value, str) else '-F', f'{key}={value}']
    data = _json(cmd, timeout)
    if not isinstance(data, dict) or data.get('errors') or not data.get('data'):
        raise GhError(f"graphql: {str(data.get('errors') if isinstance(data, dict) else data)[:300]}")
    return data['data']


def repo_path(rest, repo):
    """repo: 'owner/name'."""
    return f'repos/{repo}/{rest}'


def _owner_name(repo):
    owner, name = repo.split('/', 1)
    return {'o': owner, 'r': name}


PR_STATE_QUERY = (
    'query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){'
    'title url state isDraft headRefOid headRefName reviewDecision isInMergeQueue mergeQueueEntry{state} mergeCommit{oid} '
    'files(first:100){nodes{path}} commits(last:1){nodes{commit{oid statusCheckRollup{state}}}}}}}'
)


def pr_state(number, repo):
    """The PR facts the waiter and the dashboard watch. A change in any value is a PR event."""
    pr = graphql(PR_STATE_QUERY, **_owner_name(repo), n=number)['repository']['pullRequest']
    if pr is None:
        raise GhError(f'PR #{number} not found')
    commit = (pr.pop('commits')['nodes'] or [{}])[0].get('commit') or {}
    pr['head'] = (commit.get('oid') or '')[:10]
    pr['checks'] = (commit.get('statusCheckRollup') or {}).get('state')
    pr['queue'] = (pr.pop('mergeQueueEntry') or {}).get('state')
    pr['merge_sha'] = (pr.pop('mergeCommit') or {}).get('oid')
    paths = [f['path'] for f in ((pr.pop('files') or {}).get('nodes') or [])]
    pr['repo'] = repo
    pr['number'] = number
    pr['paths'] = paths if len(paths) < 100 else None  # the query reads 100 files: a longer list is unknown
    return pr


SHIP_QUERY = (
    'query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){'
    'state isDraft headRefOid reviewDecision mergeStateStatus isInMergeQueue labels(first:50){nodes{name}} '
    'reviewThreads(first:100){nodes{isResolved} pageInfo{hasNextPage}}}}}'
)


def ship_facts(number, repo):
    """What the self-approve duty needs: draft, head, labels, review threads, checks and changed files."""
    pr = graphql(SHIP_QUERY, **_owner_name(repo), n=number)['repository']['pullRequest']
    checks = _json(['gh', 'pr', 'checks', str(number), '--repo', repo, '--json', 'name,bucket'], 60) \
        if pr['state'] == 'OPEN' else []
    return {
        'number': number, 'state': pr['state'], 'draft': pr['isDraft'], 'head': pr['headRefOid'],
        'review_decision': pr['reviewDecision'], 'merge_state': pr['mergeStateStatus'],
        'in_queue': pr['isInMergeQueue'], 'labels': [label['name'] for label in pr['labels']['nodes']],
        'unresolved_threads': sum(not t['isResolved'] for t in pr['reviewThreads']['nodes']),
        'more_threads': pr['reviewThreads']['pageInfo']['hasNextPage'],
        'checks': [{'name': c['name'], 'bucket': c['bucket']} for c in checks or []],
        'files': pr_files(number, repo) if pr['state'] == 'OPEN' else [],
    }


def merge_method(repo, base):
    """The method flag that `gh pr merge` needs without a terminal, or None when a merge queue decides it."""
    found = graphql('query($o:String!,$r:String!,$b:String!){repository(owner:$o,name:$r){'
                    'mergeQueue(branch:$b){id} viewerDefaultMergeMethod}}', **_owner_name(repo), b=base)['repository']
    return None if found['mergeQueue'] else f"--{found['viewerDefaultMergeMethod'].lower()}"


def pr_files(number, repo):
    return [f['filename'] for f in api(repo_path(f'pulls/{number}/files?per_page=100', repo), paginate=True, timeout=60)]


_GATE_FILES = {}


def _path_list(source, answer):
    try:
        value = json.loads(base64.b64decode(answer['content']))
    except (KeyError, TypeError, ValueError) as error:
        raise GhError(f'{source}: not a JSON file: {error}') from error
    if not isinstance(value, list) or not all(isinstance(path, str) for path in value):
        raise GhError(f'{source}: not a JSON list of paths')
    return value


def gate_files(repo, settings):
    """The approval-gate files (entries ending in / are folders): approval setting `gate_files`, plus the JSON list
    in the repo file `gate_files_from` when set (read from GitHub, cached for 10 minutes)."""
    found = list(settings.get('gate_files') or [])
    source = settings.get('gate_files_from')
    if source:
        at, value = _GATE_FILES.get((repo, source), (0.0, None))
        if value is None or time.time() - at > 600:
            value = _path_list(source, api(repo_path(f'contents/{source}', repo)))
            _GATE_FILES[(repo, source)] = (time.time(), value)
        found += value
    return found


def latest_owner_review(number, repo):
    """The owner's newest review that decides (APPROVED, CHANGES_REQUESTED or DISMISSED), or None."""
    reviews = api(repo_path(f'pulls/{number}/reviews?per_page=100', repo), paginate=True)
    owner = config.owner_login()
    deciding = [r for r in reviews if (r.get('user') or {}).get('login') == owner
                and r.get('state') in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED')]
    return deciding[-1] if deciding else None


def deploy_pattern(settings):
    """Deploy workflows: releases setting `deploy_run_pattern` (a regular expression on the workflow name)."""
    return re.compile(settings.get('deploy_run_pattern') or r'deploy|release', re.I)


@functools.lru_cache(maxsize=4096)
def contains(sha, commit, repo):
    """True when the commit's history has sha in it. Two commits never change, so the answer is kept."""
    return api(repo_path(f'compare/{sha}...{commit}', repo))['status'] in ('ahead', 'identical')


def later_deploy_runs(merge_sha, repo, base, settings):
    """The deploy runs that hold the merge, or None when a day passed without one: nothing is left to wait for.
    A merge queue pushes several commits at once, so the deploy often runs on a later base-branch commit."""
    date = api(repo_path(f'commits/{merge_sha}', repo))['commit']['committer']['date']
    # GitHub lists newest first. Anchor the search at merge time so recent unrelated
    # runs cannot displace the batch that actually shipped this PR.
    start = datetime.fromisoformat(date.replace('Z', '+00:00')).replace(second=0, microsecond=0)
    end = start + timedelta(days=1)
    window = f'{start:%Y-%m-%dT%H:%M:%SZ}..{end:%Y-%m-%dT%H:%M:%SZ}'
    path = repo_path(f'actions/runs?branch={base}&event=push&per_page=100&created={window}', repo)
    pages = api(path, paginate=True)
    runs = [r for page in pages for r in page['workflow_runs']]
    if pages and len(runs) < pages[0].get('total_count', 0):
        raise GhError('Incomplete deployment history')
    pattern = deploy_pattern(settings)
    candidates = [r for r in runs if pattern.search(r['name'])]
    found = []
    for run in sorted(candidates, key=lambda r: r['created_at']):
        if contains(merge_sha, run['head_sha'], repo):
            found.append(run)
            if len({r['head_sha'] for r in found}) > 1:
                found.pop()
                break
    if not found and datetime.now(start.tzinfo) > end:
        return None
    return found


_RELEASED = set()


def release_state(pr, settings, base='main'):
    """Released = every deploy run of the merge commit finished well. Cached once released: a live commit stays live.

    settings: the releases area settings ({} when the area is off: a merge is then the release). A PR whose files
    all sit under `applied_before_merge` prefixes was released before it merged.
    Returns {state, url, run_id}; state is released, releasing, approval, failed or unknown (gh failed)."""
    paths = pr.get('paths') or []
    early = tuple(settings.get('applied_before_merge') or ())
    if not settings or not pr.get('merge_sha') or (pr['repo'], pr['merge_sha']) in _RELEASED or \
            (early and paths and all(p.startswith(early) for p in paths)):
        return {'state': 'released', 'url': pr.get('url'), 'run_id': None}
    state = _release_state(pr, settings, base)
    if state['state'] == 'released':
        _RELEASED.add((pr['repo'], pr['merge_sha']))
    return state


def _release_state(pr, settings, base):
    repo = pr['repo']
    pattern = deploy_pattern(settings)
    try:
        runs = [r for r in api(repo_path(f"actions/runs?head_sha={pr['merge_sha']}&event=push&per_page=50", repo))['workflow_runs']
                if pattern.search(r['name'])]
        if not runs:
            runs = later_deploy_runs(pr['merge_sha'], repo, base, settings)
            if runs is None:
                return {'state': 'released', 'url': pr.get('url'), 'run_id': None}
    except (GhError, KeyError, TypeError):
        return {'state': 'unknown', 'url': pr.get('url'), 'run_id': None}
    if runs and pr.get('paths') is None and pr.get('number'):
        try:
            pr['paths'] = pr_files(pr['number'], repo)
        except (GhError, KeyError, TypeError):
            pass
    if runs:
        runs = [r for r in runs if deploys_this_pr(r, pr.get('paths'), settings)
                and not superseded(r, pr['merge_sha'], repo, base)]
        if not runs:
            return {'state': 'released', 'url': pr.get('url'), 'run_id': None}
    return release_from_runs(runs, pr, settings)


def deploys_this_pr(run, paths, settings):
    """A deploy workflow of one app says nothing about a PR that does not touch the app's paths. Releases settings
    `run_filters` (checked first) and `apps` give {workflow_name, paths, except_paths}; other runs concern every PR."""
    if paths is None:
        return True
    for rule in [*(settings.get('run_filters') or []), *(settings.get('apps') or [])]:
        name = rule.get('workflow_name')
        if name and re.search(name, run.get('name') or '', re.I):
            touched = tuple(p.rstrip('*') for p in rule.get('paths') or [])
            skipped = tuple(rule.get('except_paths') or ())
            return any(path.startswith(touched) and not (skipped and path.startswith(skipped)) for path in paths)
    return True


HARMLESS = ('success', 'skipped', 'cancelled', 'neutral')


def superseded(run, merge_sha, repo, base):
    """A deploy run that did not succeed (it waits, failed, or hangs in GitHub's queue) is obsolete when a later run of
    the same workflow succeeded on a base-branch commit that contains the merge: that run already shipped this change."""
    if run.get('conclusion') in HARMLESS or not run.get('workflow_id'):
        return False
    try:
        later = api(repo_path(f"actions/workflows/{run['workflow_id']}/runs?branch={base}&status=success"
                              f"&created=>{run['created_at']}&per_page=5", repo))['workflow_runs']
        return any(contains(merge_sha, other['head_sha'], repo) for other in later)
    except (GhError, KeyError, TypeError):
        return False


def release_from_runs(runs, pr, settings):
    if not runs:
        return {'state': 'releasing', 'url': f"https://github.com/{pr['repo']}/commit/{pr['merge_sha']}", 'run_id': None}
    failed = [r for r in runs if r['status'] == 'completed'
              and r['conclusion'] not in HARMLESS]
    first = [re.compile(a['workflow_name'], re.I) for a in settings.get('apps') or []
             if a.get('deploy_first') and a.get('workflow_name')]
    # An app that must go live first (deploy_first, for example the API its clients call) shows its approval first.
    waiting = sorted((r for r in runs if r['status'] == 'waiting'),
                     key=lambda r: not any(p.search(r.get('name') or '') for p in first))
    running = [r for r in runs if r['status'] != 'completed']
    if all(r['conclusion'] == 'cancelled' for r in runs if r['status'] == 'completed') and not waiting and not running:
        running = runs  # a newer push took over: its run ships this change
    for state, group in (('failed', failed), ('approval', waiting), ('releasing', running), ('released', runs)):
        if group:
            return {'state': state, 'url': group[0]['html_url'], 'run_id': group[0].get('id'), 'name': group[0].get('name'),
                    'waiting': [{'name': r.get('name'), 'url': r['html_url']} for r in waiting]}
