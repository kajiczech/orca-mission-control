"""The facts of a PR, read from recorded gh answers, and what they allow."""
import os
import unittest
from unittest import mock

from lib import gh, phases, shipping
from testing.fakegh import fake_gh

HEAD = 'a' * 40
SETTINGS = {'mode': 'BOT_THEN_LABEL', 'label': 'self-approve', 'protected_paths': [], 'gate_files': []}
ITEM = {'Item': 'fix', '_phase': phases.parse('APPROVAL')}
REVIEWED = [{'item': 'fix', 'step': 'REVIEW', 'verdict': 'PASS', 'head': HEAD}]


class ShipFacts(unittest.TestCase):
    def facts(self, checks=({'name': 'Quality', 'bucket': 'pass'},), resolved=(True,), more_threads=False, **changes):
        pr = {'state': 'OPEN', 'isDraft': False, 'headRefOid': HEAD, 'reviewDecision': 'APPROVED',
              'mergeStateStatus': 'CLEAN', 'isInMergeQueue': False, 'labels': {'nodes': [{'name': 'self-approve'}]},
              'reviewThreads': {'nodes': [{'isResolved': r} for r in resolved],
                                'pageInfo': {'hasNextPage': more_threads}}, **changes}
        folder, answers = fake_gh({
            f'api graphql -f query={gh.SHIP_QUERY} -f o=acme -f r=shop -F n=7':
                {'data': {'repository': {'pullRequest': pr}}},
            'pr checks 7 --repo acme/shop --json name,bucket': list(checks),
            'api repos/acme/shop/pulls/7/files?per_page=100 --paginate --slurp':
                [[{'filename': 'app/a.py'}], [{'filename': 'app/b.py'}]],
        })
        env = {'PATH': os.pathsep.join([folder, os.environ['PATH']]), 'GH_FIXTURES': answers,
               'GH_CALLS': os.path.join(folder, 'calls')}
        with mock.patch.dict(os.environ, env):
            return gh.ship_facts(7, 'acme/shop')

    def action(self, **changes):
        return shipping.decide(self.facts(**changes), ITEM, REVIEWED, True, True, SETTINGS)['action']

    def test_a_ready_pr_merges(self):
        facts = self.facts()
        self.assertEqual((facts['head'], facts['labels'], facts['unresolved_threads']), (HEAD, ['self-approve'], 0))
        self.assertEqual(facts['files'], ['app/a.py', 'app/b.py'])
        self.assertEqual(self.action(), 'merge')

    def test_a_draft_waits(self):
        self.assertIsNone(self.action(isDraft=True))

    def test_an_unresolved_thread_waits(self):
        self.assertEqual(self.facts(resolved=(True, False))['unresolved_threads'], 1)
        self.assertIsNone(self.action(resolved=(True, False)))

    def test_threads_beyond_the_first_page_wait(self):
        self.assertIsNone(self.action(more_threads=True))

    def with_check(self, bucket):
        return self.action(checks=[{'name': 'Quality', 'bucket': 'pass'}, {'name': 'e2e', 'bucket': bucket}])

    def test_a_failed_or_running_check_waits(self):
        self.assertIsNone(self.with_check('fail'))
        self.assertIsNone(self.with_check('pending'))

    def test_a_cancelled_check_waits(self):
        self.assertIsNone(self.with_check('cancel'))

    def test_a_skipped_check_does_not_hold_the_pr(self):
        self.assertEqual(self.with_check('skipping'), 'merge')


if __name__ == '__main__':
    unittest.main()
