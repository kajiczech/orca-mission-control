"""tracker-github: label status, closed reasons, set-status commands."""
import json
import unittest
from unittest import mock

import github_lib

REPO = {'id': 'shop', 'github': 'acme/shop'}


def issue(number, state='OPEN', reason=None, labels=()):
    return {'number': number, 'title': f't{number}', 'state': state, 'stateReason': reason,
            'labels': [{'name': n} for n in labels], 'url': f'https://github.com/acme/shop/issues/{number}'}


class Status(unittest.TestCase):
    def test_two_labels_most_advanced_wins(self):
        found = github_lib.state_of(issue(1, labels=('status: in review', 'status: todo', 'bug')), {})
        self.assertEqual(found, 'IN_REVIEW')
        self.assertEqual(github_lib.state_of(issue(2, labels=('bug',)), {}), 'TODO')

    def test_closed_not_planned_is_canceled(self):
        self.assertEqual(github_lib.state_of(issue(1, 'CLOSED', 'NOT_PLANNED'), {}), 'CANCELED')
        self.assertEqual(github_lib.state_of(issue(2, 'CLOSED', 'COMPLETED'), {}), 'DONE')

    def test_custom_labels(self):
        settings = {'labels': {'IN_PROGRESS': 'doing'}}
        self.assertEqual(github_lib.state_of(issue(1, labels=('doing',)), settings), 'IN_PROGRESS')

    def test_issues_shape_and_label_filter(self):
        run = mock.Mock(return_value=mock.Mock(returncode=0, stdout=json.dumps([issue(7, labels=('status: todo',))])))
        rows = github_lib.issues('cart', REPO, {}, run=run)
        self.assertEqual(rows, [{'key': '#7', 'title': 't7', 'state': 'TODO', 'url': 'https://github.com/acme/shop/issues/7'}])
        self.assertIn('--label', run.call_args[0][0])

    def test_set_status_moves_one_label(self):
        run = mock.Mock(return_value=mock.Mock(returncode=0, stdout='', stderr=''))
        github_lib.set_status('#7', 'IN_REVIEW', REPO, {}, run=run)
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[:4], ['gh', 'issue', 'edit', '7'])
        self.assertEqual(cmd[cmd.index('--add-label') + 1], 'status: in review')
        self.assertEqual(cmd.count('--remove-label'), 2)
        github_lib.set_status('#7', 'CANCELED', REPO, {}, run=run)
        self.assertEqual(run.call_args[0][0][-2:], ['--reason', 'not planned'])


if __name__ == '__main__':
    unittest.main()
