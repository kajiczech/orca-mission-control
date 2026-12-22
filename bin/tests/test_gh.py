"""How GitHub answers are read."""
import json
import unittest
from unittest import mock

from lib import gh


class GraphQL(unittest.TestCase):
    def test_graphql_names_the_pr_repo(self):
        pr = {'title': 't', 'url': 'u', 'state': 'OPEN', 'isDraft': False, 'headRefOid': 'abc', 'headRefName': 'b',
              'reviewDecision': None, 'isInMergeQueue': False, 'mergeQueueEntry': None, 'mergeCommit': None,
              'files': {'nodes': []}, 'commits': {'nodes': []}}
        with mock.patch.object(gh.proc, 'run', return_value=mock.Mock(
                returncode=0, stdout=json.dumps({'data': {'repository': {'pullRequest': pr}}}))) as run:
            found = gh.pr_state(7, 'acme/docs')
        argv = run.call_args[0][0]
        self.assertIn('o=acme', argv)
        self.assertIn('r=docs', argv)
        self.assertEqual(argv[argv.index('o=acme') - 1], '-f')
        self.assertEqual(found['repo'], 'acme/docs')
        self.assertEqual(found['number'], 7)  # release_state reads the files of a long PR by its number

    def test_graphql_empty_output_is_a_gh_error(self):
        with mock.patch.object(gh.proc, 'run', return_value=mock.Mock(returncode=0, stdout='')):
            with self.assertRaises(gh.GhError):
                gh.graphql('query { viewer { login } }')


if __name__ == '__main__':
    unittest.main()
