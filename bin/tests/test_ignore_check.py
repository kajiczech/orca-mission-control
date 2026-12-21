"""mc-ignore-check: ignore entries come first; a home inside a repo uses that repo's exclude file."""
import os
import sys
import tempfile
import unittest

from lib import config, ignore, proc

SCRIPT = os.path.join(config.PLUGIN, 'bin', 'mc-ignore-check')


class Ignore(unittest.TestCase):
    def test_ignore_entries_exist_before_any_personal_file(self):
        home = os.path.join(os.path.realpath(tempfile.mkdtemp()), 'mc-home')
        result = proc.run([sys.executable, SCRIPT, home], timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.listdir(home), ['.gitignore'])
        lines = open(os.path.join(home, '.gitignore')).read().splitlines()
        for entry in ('config.toml', 'setup-draft.toml', 'PLAYBOOK.md', 'local/', 'issues/', 'projects/', 'actions.jsonl'):
            self.assertIn(entry, lines)
        proc.run([sys.executable, SCRIPT, home], timeout=60)
        self.assertEqual(open(os.path.join(home, '.gitignore')).read().count('config.toml'), 1)

    def test_home_inside_repo_is_excluded(self):
        repo = os.path.realpath(tempfile.mkdtemp())
        proc.check(['git', '-C', repo, 'init', '-q'])
        home = os.path.join(repo, 'tools', 'mc')
        self.assertEqual(ignore.ensure(home), [])
        self.assertFalse(os.path.exists(os.path.join(home, '.gitignore')))
        exclude = open(os.path.join(repo, '.git', 'info', 'exclude')).read()
        self.assertIn('/tools/mc/config.toml', exclude)
        for name in ignore.CHECKED:
            self.assertEqual(proc.run(['git', '-C', home, 'check-ignore', '-q', '--no-index', name]).returncode, 0, name)
        self.assertEqual(proc.check(['git', '-C', repo, 'status', '--porcelain']), '')


if __name__ == '__main__':
    unittest.main()
