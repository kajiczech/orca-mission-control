"""A teammate's pull request that the owner reviews: the facts, the guide and what changed since the approval."""
import json
import os

from lib import gh, proc


def details(folder, item, repo):
    """What the Reviews box shows: the guide, the PR facts, and whether the owner already approved."""
    number = item.split('-', 1)[1]
    guide = f'{folder}/plans/{item}.md'
    out = proc.run(['gh', 'pr', 'view', number, '--repo', repo, '--json',
                    'title,author,url,headRefOid,headRefName,state,isDraft,additions,deletions,files']).stdout
    try:
        pr = json.loads(out)
    except json.JSONDecodeError:
        pr = {}
    try:
        decision = gh.latest_owner_review(number, repo)
    except gh.GhError:
        decision = None
    approval = decision if decision and decision.get('state') == 'APPROVED' else None
    return {
        'guide': open(guide, encoding='utf-8').read() if os.path.isfile(guide) else '',
        'number': number, 'title': pr.get('title'), 'author': (pr.get('author') or {}).get('login'),
        'branch': pr.get('headRefName'), 'head': pr.get('headRefOid'), 'state': pr.get('state'), 'draft': pr.get('isDraft'),
        'additions': pr.get('additions'), 'deletions': pr.get('deletions'),
        'files': [{'path': f['path'], 'add': f['additions'], 'del': f['deletions']} for f in pr.get('files', [])],
        'approved': approval is not None,
        'since': changes_since_approval(number, pr.get('headRefOid'), repo, approval),
    }


def changes_since_approval(number, head, repo, approval):
    """Show changes only while the owner's latest deciding review is approval."""
    base = (approval or {}).get('commit_id')
    if not base or not head or base == head:
        return None
    try:
        shas = [c['sha'] for c in gh.api(gh.repo_path(f'pulls/{number}/commits?per_page=100', repo), paginate=True)]
        commits, files = [], {}
        for sha in shas[shas.index(base) + 1:] if base in shas else shas:
            detail = gh.api(gh.repo_path(f'commits/{sha}', repo))
            merge = len(detail.get('parents', [])) > 1
            commits.append({'sha': sha[:10], 'title': (detail.get('commit') or {}).get('message', '').split('\n')[0],
                            'author': (detail.get('author') or {}).get('login'), 'merge': merge})
            if not merge:  # a merge of main brings other people's work, not the author's change
                for f in detail.get('files', []):
                    found = files.setdefault(f['filename'], {'path': f['filename'], 'add': 0, 'del': 0})
                    found['add'] += f['additions']
                    found['del'] += f['deletions']
    except gh.GhError:
        return None
    if not any(not c['merge'] for c in commits):
        return None
    return {'approved_at': approval.get('submitted_at'), 'base': base, 'commits': commits,
            'files': list(files.values()), 'url': f'https://github.com/{repo}/pull/{number}/files/{base}..{head}'}
