"""How GitHub answers are read."""
import base64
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


class Reads(unittest.TestCase):
    def test_a_gate_file_list_that_is_no_list_is_a_gh_error(self):
        for text in ('{"a": 1}', '[1]', 'not json'):
            with mock.patch.object(gh, 'api', return_value={'content': base64.b64encode(text.encode()).decode()}), \
                    self.assertRaisesRegex(gh.GhError, 'gates.json'):
                gh.gate_files('acme/shop', {'gate_files_from': 'gates.json'})
        with mock.patch.object(gh, 'api', return_value=[]), self.assertRaises(gh.GhError):  # the path is a folder
            gh.gate_files('acme/shop', {'gate_files_from': 'gates.json'})

    def test_the_merge_method_is_named_only_without_a_queue(self):
        for queue, method in ((None, '--squash'), ({'id': 'q'}, None)):
            answer = {'repository': {'mergeQueue': queue, 'viewerDefaultMergeMethod': 'SQUASH'}}
            with mock.patch.object(gh, 'graphql', return_value=answer):
                self.assertEqual(gh.merge_method('acme/shop', 'main'), method)


if __name__ == '__main__':
    unittest.main()
