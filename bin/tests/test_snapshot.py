"""One read of the boards: a broken project is reported and does not stop the others."""
import unittest
from unittest import mock

from lib import config, orca, snapshot


class Projects(unittest.TestCase):
    def test_a_project_with_an_unknown_repo_is_left_out_and_reported(self):
        good = mock.Mock(id='good', runs=[], board=mock.Mock(items=[]))
        bad = mock.Mock(id='bad', runs=[], board=mock.Mock(items=[]))
        type(bad).repo = mock.PropertyMock(side_effect=config.ConfigError('unknown repo id: shpo'))
        with mock.patch.object(orca, 'worktrees', return_value=[]):
            snap = snapshot.Snapshot([bad, good])
        self.assertEqual(snap.projects, [good])
        self.assertEqual(snap.errors, {'project:bad': 'unknown repo id: shpo'})


if __name__ == '__main__':
    unittest.main()
