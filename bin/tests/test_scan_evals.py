"""Evals for the setup scan: each evals/scan/<name>/ builds a repo (fixture.json) with neutral data and lists the
facts that mc-scan local and mc-scan github must find (expected.json). A scan change cannot quietly lose a fact."""
import glob
import json
import os
import tempfile
import unittest
from unittest import mock

from lib import config, proc
from lib.scan import github_repo, local_repo
from testing import shimtools
from testing.fakegh import fake_gh

EVALS = os.path.join(config.PLUGIN, 'evals', 'scan')


def build_repo(spec, path):
    """A git repo from the fixture: remote, files, and commits with the given subjects."""
    def git(*args):
        proc.check(['git', '-C', path, *args])
    git('init', '-q', '-b', spec.get('base', 'main'))
    git('remote', 'add', 'origin', f"git@github.com:{spec['github']}.git")
    for name, text in spec.get('files', {}).items():
        target = os.path.join(path, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, 'w') as f:
            f.write(text if isinstance(text, str) else json.dumps(text))
    git('add', '-A')
    for subject in spec.get('commits', ['initial']):
        git('commit', '-q', '--allow-empty', '-m', subject)


def gh_answers(spec):
    """The fake gh answers of a fixture's `gh` section, keyed by the exact argv the scan sends."""
    repo, base, gh = spec['github'], spec.get('base', 'main'), spec.get('gh', {})
    owner, name = repo.split('/')
    out = {f'api repos/{repo}': {'default_branch': base, **gh.get('repo', {})},
           f'api repos/{repo}/rulesets': [{'id': r['id'], 'name': r['name']} for r in gh.get('rulesets', [])],
           f'api graphql -f query={github_repo.QUEUE} -f o={owner} -f r={name} -f b={base}':
               {'data': {'repository': {'mergeQueue': {'url': 'x'} if gh.get('merge_queue') else None}}}}
    for ruleset in gh.get('rulesets', []):
        out[f"api repos/{repo}/rulesets/{ruleset['id']}"] = ruleset
    if 'protection' in gh:
        out[f'api repos/{repo}/branches/{base}/protection'] = gh['protection']
    out[f'api repos/{repo}/environments?per_page=100'] = {'environments': gh.get('environments', [])}
    out[f'pr list --repo {repo} --state merged --limit 50 --json number,title,headRefName,labels,reviews,author'] = \
        gh.get('merged', [])
    for bot in gh.get('bots', []):
        out[f'api users/{bot}[bot]'] = {'login': f'{bot}[bot]', 'type': 'Bot'}
    return out


def matches(expected, actual):
    """A dict matches when every expected key matches; anything else must be equal."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        return all(k in actual and matches(v, actual[k]) for k, v in expected.items())
    return expected == actual


def misses(facts, expected, absent):
    by_key = {}
    for fact in facts:
        by_key.setdefault(fact.key, []).append(fact.value)
    out = [f"missing {e['key']} = {json.dumps(e['value'])}" for e in expected
           if not any(matches(e['value'], value) for value in by_key.get(e['key'], []))]
    return out + [f'unexpected {key}: {by_key[key]}' for key in absent if key in by_key]


class ScanEvals(unittest.TestCase):
    def test_there_are_evals(self):
        self.assertGreaterEqual(len(glob.glob(os.path.join(EVALS, '*', 'expected.json'))), 4)

    def test_scan_evals_match_expected(self):
        for folder in sorted(glob.glob(os.path.join(EVALS, '*'))):
            with self.subTest(eval=os.path.basename(folder)):
                spec = json.load(open(os.path.join(folder, 'fixture.json')))
                expected = json.load(open(os.path.join(folder, 'expected.json')))
                path = os.path.realpath(self.enterContext(tempfile.TemporaryDirectory()))
                build_repo(spec, path)
                local = local_repo.scan(path)
                gh_folder, answers = fake_gh(gh_answers(spec))
                env = {'PATH': os.pathsep.join([shimtools.SHIM, gh_folder, '/usr/bin', '/bin']), 'MC_DRY': '1',
                       'GH_FIXTURES': answers, 'GH_CALLS': os.path.join(gh_folder, 'calls.log'),
                       'MC_SHIM_LOG': os.path.join(gh_folder, 'shim.log')}
                with mock.patch.dict(os.environ, env):
                    remote = github_repo.scan(spec['github'])
                absent = expected.get('absent', {})
                problems = misses(local, expected.get('local', []), absent.get('local', [])) + \
                    misses(remote, expected.get('github', []), absent.get('github', []))
                self.assertEqual(problems, [])


if __name__ == '__main__':
    unittest.main()
