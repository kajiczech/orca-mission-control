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
        self.assertEqual(github_lib.state_of(issue(2, labels=('bug',)), {}), 'BACKLOG')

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

    def test_a_full_or_failed_listing_is_an_error(self):
        full = json.dumps([issue(1)] * github_lib.LIMIT)
        for answer in (mock.Mock(returncode=0, stdout=full), mock.Mock(returncode=1, stdout='', stderr='HTTP 502')):
            with self.assertRaises(SystemExit):
                github_lib.issues('*', REPO, {}, run=mock.Mock(return_value=answer))


class SetStatus(unittest.TestCase):
    def set(self, wanted, state='OPEN', fails=None):
        """The answer, and the gh issue commands that ran. `fails` names the command that exits 1."""
        ran = []

        def run(cmd, timeout):
            ran.append(cmd[2])
            self.last = cmd
            if cmd[2] == fails:
                return mock.Mock(returncode=1, stdout='', stderr='HTTP 403')
            return mock.Mock(returncode=0, stdout=json.dumps({'state': state}) if cmd[2] == 'view' else '', stderr='')
        return github_lib.set_status('#7', wanted, REPO, {}, run=run), ran

    def test_moves_one_label(self):
        out, ran = self.set('IN_REVIEW')
        self.assertEqual((out['ok'], ran), (True, ['view', 'edit']))
        self.assertEqual(self.last[self.last.index('--add-label') + 1], 'status: in review')
        self.assertEqual(self.last.count('--remove-label'), 2)
        self.set('BACKLOG')
        self.assertEqual((self.last.count('--add-label'), self.last.count('--remove-label')), (0, 3))

    def test_ended_status_closes_with_the_reason(self):
        self.assertEqual(self.set('CANCELED')[1], ['close'])
        self.assertEqual(self.last[-2:], ['--reason', 'not planned'])

    def test_open_status_reopens_a_closed_issue(self):
        self.assertEqual(self.set('IN_PROGRESS', state='CLOSED')[1], ['view', 'reopen', 'edit'])

    def test_a_failed_command_is_reported_and_stops_the_rest(self):
        for command, expected in [('view', ['view']), ('reopen', ['view', 'reopen']), ('edit', ['view', 'reopen', 'edit'])]:
            out, ran = self.set('TODO', state='CLOSED', fails=command)
            self.assertEqual((out['ok'], out['message'], ran), (False, 'HTTP 403', expected))


if __name__ == '__main__':
    unittest.main()
