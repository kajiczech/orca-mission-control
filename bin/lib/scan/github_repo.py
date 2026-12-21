"""Facts from GitHub (read-only gh calls): rules and protection, merge settings and queue, environments, who
approves merged PRs, labels and naming habits, deploy runs, and the person's own PRs and reviews. A call that fails
(no permission, not found) becomes a `note` fact; the scan goes on."""
import collections
import json

from lib import proc
from lib.scan import Fact

QUEUE = 'query($o: String!, $r: String!, $b: String!) { repository(owner: $o, name: $r) { mergeQueue(branch: $b) { url } } }'


class Reader:
    def __init__(self, repo):
        self.repo = repo
        self.notes = []

    def api(self, path):
        result = proc.run(['gh', 'api', path], timeout=60)
        return self._parse(result, path)

    def is_bot(self, login):
        """gh lists a GitHub App reviewer without its [bot] suffix; the REST user `<login>[bot]` says it is a bot.
        A failed lookup means a person (no note: most logins are people)."""
        result = proc.run(['gh', 'api', f'users/{login}[bot]'], timeout=60)
        try:
            return result.returncode == 0 and json.loads(result.stdout or '{}').get('type') == 'Bot'
        except ValueError:
            return False

    def graphql(self, query, **fields):
        result = proc.run(['gh', 'api', 'graphql', '-f', f'query={query}',
                           *[a for k, v in fields.items() for a in ('-f', f'{k}={v}')]], timeout=60)
        return self._parse(result, 'graphql')

    def pr_list(self, *args):
        result = proc.run(['gh', 'pr', 'list', '--repo', self.repo, *args], timeout=60)
        return self._parse(result, 'gh pr list')

    def run_list(self):
        result = proc.run(['gh', 'run', 'list', '--repo', self.repo, '--limit', '30',
                           '--json', 'name,event,conclusion,headBranch,createdAt'], timeout=60)
        return self._parse(result, 'gh run list')

    def reviewed(self):
        result = proc.run(['gh', 'search', 'prs', '--reviewed-by=@me', '--repo', self.repo, '--limit', '30',
                           '--json', 'number,title'], timeout=60)
        return self._parse(result, 'gh search prs')

    def _parse(self, result, what):
        if result.returncode != 0:
            self.notes.append(Fact('note', f'{what}: not readable', what, (result.stderr or result.stdout).strip()[:200]))
            return None
        try:
            return json.loads(result.stdout or 'null')
        except ValueError:
            self.notes.append(Fact('note', f'{what}: output is not JSON', what))
            return None


def _repo_facts(r, repo):
    info = r.api(f'repos/{repo}')
    if not info:
        return [], 'main'
    base = info.get('default_branch', 'main')
    methods = [m for m, key in (('merge', 'allow_merge_commit'), ('squash', 'allow_squash_merge'), ('rebase', 'allow_rebase_merge'))
               if info.get(key)]
    return [Fact('default_branch', base, f'repos/{repo}'), Fact('merge_methods', methods, f'repos/{repo}')], base


def _rules(r, repo, base):
    checks, approvals, facts = {}, [], []
    queue = False
    for ruleset in r.api(f'repos/{repo}/rulesets') or []:
        detail = r.api(f"repos/{repo}/rulesets/{ruleset['id']}") or {}
        for rule in detail.get('rules') or []:
            params = rule.get('parameters') or {}
            if rule.get('type') == 'required_status_checks':
                for check in params.get('required_status_checks') or []:
                    checks.setdefault(check['context'], []).append(f"ruleset {detail.get('name', ruleset['id'])}")
            elif rule.get('type') == 'pull_request':
                approvals.append((params.get('required_approving_review_count', 0), f"ruleset {detail.get('name')}"))
            elif rule.get('type') == 'merge_queue':
                queue = True
    protection = r.api(f'repos/{repo}/branches/{base}/protection')
    if protection:
        for context in (protection.get('required_status_checks') or {}).get('contexts') or []:
            checks.setdefault(context, []).append('branch protection')
        reviews = protection.get('required_pull_request_reviews') or {}
        if reviews:
            approvals.append((reviews.get('required_approving_review_count', 0), 'branch protection'))
    owner, name = repo.split('/', 1)
    found = r.graphql(QUEUE, o=owner, r=name, b=base)
    if found and ((found.get('data') or {}).get('repository') or {}).get('mergeQueue'):
        queue = True
    if checks:
        facts.append(Fact('required_checks', sorted(checks), 'rulesets and branch protection',
                          '; '.join(f"{c}: {', '.join(s)}" for c, s in sorted(checks.items()))))
    if approvals:
        count, source = max(approvals)
        facts.append(Fact('required_approvals', count, source))
    facts.append(Fact('merge_queue', queue, 'rulesets and GraphQL mergeQueue'))
    return facts


def _environments(r, repo):
    facts = []
    for env in (r.api(f'repos/{repo}/environments?per_page=100') or {}).get('environments') or []:
        reviewers = [(x.get('reviewer') or {}).get('login') or (x.get('reviewer') or {}).get('slug')
                     for rule in env.get('protection_rules') or [] if rule.get('type') == 'required_reviewers'
                     for x in rule.get('reviewers') or []]
        facts.append(Fact('environment', {'name': env['name'], 'reviewers': [x for x in reviewers if x]}, f'repos/{repo}/environments'))
    return facts


def _merged(r):
    prs = r.pr_list('--state', 'merged', '--limit', '50', '--json', 'number,title,headRefName,labels,reviews,author')
    if not prs:
        return []
    total = len(prs)
    approvers = collections.Counter(login for pr in prs for login in
                                    {(rv.get('author') or {}).get('login') for rv in pr.get('reviews') or [] if rv.get('state') == 'APPROVED'})
    labels = collections.Counter(label['name'] for pr in prs for label in pr.get('labels') or [])
    facts = []
    for login, n in approvers.most_common(5):
        if not login:
            continue
        bot = login.endswith('[bot]') or r.is_bot(login)
        login = login if not bot or login.endswith('[bot]') else f'{login}[bot]'
        facts.append(Fact('approver', {'login': login, 'prs': n, 'bot': bot}, 'last merged PRs',
                          f'{n} of {total} merged PRs approved by {login}'))
    unapproved = sum(1 for pr in prs if not any(rv.get('state') == 'APPROVED' for rv in pr.get('reviews') or []))
    facts.append(Fact('merged_without_approval', unapproved, 'last merged PRs', f'{unapproved} of {total} merged PRs had no approval'))
    if labels:
        facts.append(Fact('labels_in_use', dict(labels.most_common(10)), 'last merged PRs'))
    facts.append(Fact('title_samples', [pr['title'] for pr in prs[:8]], 'last merged PRs'))
    facts.append(Fact('branch_samples', [pr['headRefName'] for pr in prs[:8]], 'last merged PRs'))
    return facts


def _runs(r):
    runs = r.run_list() or []
    names = collections.Counter(run['name'] for run in runs)
    return [Fact('workflow_runs', dict(names.most_common(10)), 'last 30 workflow runs',
                 f"{sum(1 for x in runs if x.get('conclusion') == 'failure')} of {len(runs)} failed")] if runs else []


def _own(r):
    facts = []
    mine = r.pr_list('--author', '@me', '--state', 'all', '--limit', '30', '--json', 'number,title,headRefName')
    if mine:
        facts.append(Fact('own_prs', [{'title': p['title'], 'branch': p['headRefName']} for p in mine[:10]], 'your last PRs',
                          f'{len(mine)} PRs'))
    reviewed = r.reviewed()
    if reviewed:
        facts.append(Fact('own_reviews', len(reviewed), 'PRs you reviewed', f'{len(reviewed)} of the last 30 searched'))
    return facts


def scan(repo):
    r = Reader(repo)
    facts, base = _repo_facts(r, repo)
    facts += _rules(r, repo, base) + _environments(r, repo) + _merged(r) + _runs(r) + _own(r)
    return facts + r.notes
