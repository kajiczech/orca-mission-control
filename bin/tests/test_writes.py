"""Write kinds in live mode: an outside write runs only when its kind is on, and leaves one actions.jsonl line."""
import json
import os
import shutil
import tempfile
import unittest

from lib import actions, config
from testing import shimtools

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def home_with_writes(**kinds):
    home = tempfile.mkdtemp(prefix='mc-home-')
    os.makedirs(os.path.join(home, 'projects'))
    body = ''.join(f'{k} = {str(v).lower()}\n' for k, v in kinds.items())
    with open(os.path.join(home, 'config.toml'), 'w') as f:
        f.write(BASE + f'\n[writes]\n{body}')
    return home


def action_rows(home):
    try:
        return [json.loads(line) for line in open(os.path.join(home, 'actions.jsonl'))]
    except FileNotFoundError:
        return []


class WriteKinds(unittest.TestCase):
    def setUp(self):
        self.fakes = shimtools.fake_bin()

    def test_off_kind_refused_live(self):
        home = home_with_writes(merge=False)
        result = shimtools.through(['gh', 'pr', 'merge', '1', '--repo', 'acme/shop'], self.fakes, dry=False, home=home)
        self.assertEqual(result.returncode, 97)
        self.assertEqual(shimtools.ran(self.fakes), [])
        self.assertEqual(action_rows(home), [])
        asks = [json.loads(line) for line in open(os.path.join(home, 'projects', 'needs.jsonl'))]
        self.assertEqual(len(asks), 1)
        self.assertIn('merge', asks[0]['ask'])
        shimtools.through(['gh', 'pr', 'merge', '2', '--repo', 'acme/shop'], self.fakes, dry=False, home=home)
        self.assertEqual(len(open(os.path.join(home, 'projects', 'needs.jsonl')).readlines()), 1)

    def test_on_kind_runs_and_logs_with_undo(self):
        home = home_with_writes(label=True)
        argv = ['gh', 'pr', 'edit', '7', '--repo', 'acme/shop', '--add-label', 'self-approve']
        self.assertEqual(shimtools.through(argv, self.fakes, dry=False, home=home).returncode, 0)
        self.assertEqual(shimtools.ran(self.fakes), [argv])
        rows = action_rows(home)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['kind'], 'label')
        self.assertEqual(rows[0]['argv'], argv)
        self.assertEqual(rows[0]['undo'], 'gh pr edit 7 --repo acme/shop --remove-label self-approve')

    def test_dry_overrides_on_kinds(self):
        home = home_with_writes(tracker=True, push=True, label=True, merge=True)
        for argv in (['gh', 'pr', 'merge', '1'], ['git', 'push'], ['gh', 'issue', 'close', '2']):
            self.assertEqual(shimtools.through(argv, self.fakes, dry=True, home=home).returncode, 97)
        self.assertEqual(action_rows(home), [])

    def test_local_git_work_not_classified(self):
        home = home_with_writes()
        for argv in (['git', 'commit', '-m', 'x'], ['git', 'rebase', 'origin/main'], ['orca', 'terminal', 'send']):
            self.assertEqual(shimtools.through(argv, self.fakes, dry=False, home=home).returncode, 0, argv)
        self.assertEqual(len(shimtools.ran(self.fakes)), 3)
        self.assertEqual(action_rows(home), [])

    def test_external_writes_are_gated_and_logged_separately(self):
        push = home_with_writes(push=True)
        allowed = home_with_writes(approval=True, release=True)
        for argv, kind in [(['gh', 'workflow', 'run', 'ci'], 'release'),
                           (['gh', 'release', 'create', 'v1'], 'release'),
                           (['gh', 'pr', 'review', '7', '--approve'], 'approval')]:
            self.assertEqual(shimtools.through(argv, self.fakes, dry=False, home=push).returncode, 97)
            self.assertEqual(shimtools.through(argv, self.fakes, dry=False, home=allowed).returncode, 0)
            self.assertEqual(action_rows(allowed)[-1]['kind'], kind)
        argv = ['curl', '-X', 'POST', 'https://example.com/x']
        self.assertEqual(shimtools.through(argv, self.fakes, dry=False, home=allowed).returncode, 97)
        self.assertNotIn(argv, shimtools.ran(self.fakes))
        self.assertEqual(shimtools.log_rows(self.fakes)[-1]['verdict'], 'refused')

    def test_push_off_refuses_git_push(self):
        home = home_with_writes(push=False)
        self.assertEqual(shimtools.through(['git', 'push', 'origin', 'x'], self.fakes, dry=False, home=home).returncode, 97)

    def test_no_config_refuses_every_kind(self):
        home = tempfile.mkdtemp()
        result = shimtools.through(['gh', 'pr', 'merge', '1'], self.fakes, dry=False, home=home)
        self.assertEqual(result.returncode, 97)
        self.assertIn('no config.toml', result.stderr)
        self.assertFalse(os.path.exists(os.path.join(home, 'projects')), 'the owner gets no ask about a switch')
        shutil.rmtree(home)

    def test_an_older_session_uses_the_shim_of_the_current_version(self):
        home = home_with_writes(push=True)
        current = os.path.join(home, 'bin', 'shim', '_shim.py')
        os.makedirs(os.path.dirname(current))
        with open(current, 'w') as f:
            f.write('import sys\nprint("current", *sys.argv[1:])\n')
        result = shimtools.through(['git', 'push', 'origin'], self.fakes, dry=False, home=home)
        self.assertEqual(result.stdout, 'current git push origin\n')
        self.assertEqual(shimtools.ran(self.fakes), [])


class UndoHints(unittest.TestCase):
    def test_hints(self):
        self.assertEqual(actions.undo_hint(['gh', 'pr', 'merge', '9'], 'merge'), 'revert PR #9')
        self.assertIn('force-push the previous SHA', actions.undo_hint(['git', 'push'], 'push'))
        self.assertIn('set it back', actions.undo_hint(['curl', 'x'], 'tracker'))

    def test_last_newest_first(self):
        home = tempfile.mkdtemp()
        for n in range(60):
            actions.append('push', ['git', 'push', str(n)], '/tmp', None, 'x', home=home)
        rows, bad = actions.last(50, home=home)
        self.assertEqual((len(rows), bad), (50, 0))
        self.assertEqual(rows[0]['argv'][-1], '59')


if __name__ == '__main__':
    unittest.main()
