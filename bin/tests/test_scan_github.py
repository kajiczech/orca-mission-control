"""mc-scan github: facts from handwritten gh fixtures, served by a fake gh that fails on any unknown call."""
import json
import os
import unittest
from unittest import mock

from lib.scan import github_repo
from testing import shimtools
from testing.fakegh import fake_gh

FIXTURES = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'fixtures', 'gh', 'shop.json')


class GitHub(unittest.TestCase):
    def scan(self, change=None):
        fixtures = json.load(open(FIXTURES))
        (change or (lambda f: None))(fixtures)
        folder, data = fake_gh(fixtures)
        log = os.path.join(folder, 'shim.log')
        env = {'PATH': os.pathsep.join([shimtools.SHIM, folder, '/usr/bin', '/bin']), 'GH_FIXTURES': data,
               'GH_CALLS': os.path.join(folder, 'calls.log'), 'MC_SHIM_LOG': log, 'MC_DRY': '1'}
        with mock.patch.dict(os.environ, env):
            facts = github_repo.scan('acme/shop')
        self.log = [json.loads(line) for line in open(log)]
        found = {}
        for fact in facts:
            found.setdefault(fact.key, []).append(fact)
        return found

    def test_approver_counts_are_facts(self):
        found = self.scan()
        bot = found['approver'][0]
        self.assertEqual(bot.value, {'login': 'review-bot[bot]', 'prs': 40, 'bot': True})
        self.assertFalse(found['approver'][1].value['bot'])
        self.assertEqual(bot.evidence, '40 of 50 merged PRs approved by review-bot[bot]')
        self.assertEqual(found['merged_without_approval'][0].value, 10)

    def test_required_checks_from_ruleset_and_protection(self):
        fact = self.scan()['required_checks'][0]
        self.assertEqual(fact.value, ['build', 'lint', 'test'])
        self.assertIn('test: ruleset main rules, branch protection', fact.evidence)

    def test_merge_queue_detected(self):
        self.assertTrue(self.scan()['merge_queue'][0].value)

        def no_queue(fixtures):
            fixtures['api repos/acme/shop/rulesets/7']['rules'].pop()
        self.assertFalse(self.scan(no_queue)['merge_queue'][0].value)

    def test_environment_reviewers_listed(self):
        envs = [f.value for f in self.scan()['environment']]
        self.assertEqual(envs, [{'name': 'production', 'reviewers': ['alice', 'ops']}, {'name': 'staging', 'reviewers': []}])

    def test_title_and_branch_samples_listed(self):
        found = self.scan()
        self.assertEqual(found['title_samples'][0].value[0], 'feat(cart): step 1')
        self.assertEqual(found['branch_samples'][0].value[0], 'alice/shop-1-cart')
        self.assertEqual(found['own_prs'][0].value[0]['branch'], 'alice/shop-3-totals')

    def test_missing_permission_is_a_note_not_a_crash(self):
        def forbidden(fixtures):
            fixtures['api repos/acme/shop/branches/main/protection'] = {'exit': 1, 'stderr': 'HTTP 403: Resource not accessible'}
            fixtures['api repos/acme/shop/environments?per_page=100'] = {'exit': 1, 'stderr': 'HTTP 404: Not Found'}
        found = self.scan(forbidden)
        notes = [f.evidence for f in found['note']]
        self.assertEqual(len(notes), 2)
        self.assertIn('403', notes[0])
        self.assertEqual(found['required_checks'][0].value, ['lint', 'test'])

    def test_scan_runs_no_write_command(self):
        self.scan()
        self.assertGreater(len(self.log), 8)
        self.assertEqual({r['verdict'] for r in self.log}, {'read'})


if __name__ == '__main__':
    unittest.main()
