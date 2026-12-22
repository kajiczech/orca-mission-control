"""bin/cleanup --apply on real git worktrees: it removes finished work only, and never work that exists nowhere else."""
import contextlib
import dataclasses
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from lib import config, machine, orca, proc, projects, snapshot
from testing.homes import load_script

BOARD = '''# shop

| Item | Orca workspace (branch) | PR | Phase |
|---|---|---|---|
| merged | shop::merged | #1 | DONE |
| running | shop::running | #2 | BUILDING |
| unpushed | shop::unpushed | #3 | DONE |
'''


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull))
        root = os.path.realpath(self.enterContext(tempfile.TemporaryDirectory()))
        self.origin, self.checkout, self.workspaces = (f'{root}/{name}' for name in ('origin', 'shop', 'workspaces'))
        self.git(root, 'init', '-q', '-b', 'main', self.origin)
        self.git(self.origin, 'commit', '-q', '--allow-empty', '-m', 'start')
        self.git(root, 'clone', '-q', self.origin, self.checkout)
        self.heads = {name: self.add_worktree(name) for name in ('merged', 'running', 'unpushed', 'stranger')}
        self.git(self.workspaces + '/unpushed', 'commit', '-q', '--allow-empty', '-m', 'not on GitHub')

        cfg = config.load()
        repo = dataclasses.replace(cfg.repos[0], checkout=self.checkout, workspaces_root=self.workspaces)
        project = mock.Mock(id='shop', board=projects.Board(BOARD))
        self.cleanup = load_script('cleanup')
        self.patch(config, 'load', dataclasses.replace(cfg, repos=[repo]))
        self.patch(projects, 'all_projects', [project])
        self.patch(snapshot, 'Snapshot', mock.Mock())
        self.patch(orca, 'worktrees', [])
        self.patch(machine, 'listening_servers', [])
        self.patch(self.cleanup, 'pull_requests', {
            name: {'headRefName': name, 'state': 'MERGED', 'number': n, 'headRefOid': head}
            for n, (name, head) in enumerate(self.heads.items(), 1)})

    def patch(self, module, name, result):
        self.enterContext(mock.patch.object(module, name, return_value=result))

    def git(self, folder, *args):
        return proc.check(['git', *args], cwd=folder).strip()

    def add_worktree(self, name):
        """A workspace with one commit that the remote has too (the command guard refuses a push in tests)."""
        path = f'{self.workspaces}/{name}'
        self.git(self.checkout, 'worktree', 'add', '-q', '-b', name, path, 'origin/main')
        self.git(path, 'commit', '-q', '--allow-empty', '-m', name)
        self.git(self.origin, 'fetch', '-q', path, f'HEAD:refs/heads/{name}')
        self.git(path, 'fetch', '-q')
        return self.git(path, 'rev-parse', 'HEAD')

    def run_cleanup(self, *flags):
        with mock.patch.object(sys, 'argv', ['cleanup', *flags]), contextlib.redirect_stdout(io.StringIO()) as out:
            self.cleanup.main()
        return out.getvalue(), sorted(os.listdir(self.workspaces))

    def branches(self):
        return self.git(self.checkout, 'branch', '--format=%(refname:short)').splitlines()

    def test_the_report_removes_nothing(self):
        report, left = self.run_cleanup()
        self.assertEqual(left, ['merged', 'running', 'stranger', 'unpushed'])
        self.assertRegex(report, r'SAFE .* owned +merged ')
        self.assertRegex(report, r'KEEP .* owned +unpushed ')

    def test_apply_removes_only_finished_work_of_mission_control(self):
        report, left = self.run_cleanup('--apply')
        self.assertEqual(left, ['running', 'stranger', 'unpushed'])
        self.assertIn('board row still in flight: kept', report)
        self.assertNotIn('merged', self.branches())
        self.assertIn('unpushed', self.branches())

    def test_apply_all_keeps_the_workspace_of_an_open_item(self):
        self.assertIn('running', self.run_cleanup('--apply-all')[1])

    def test_work_that_appears_after_the_report_is_kept(self):
        verdicts = {}

        def verdict(path, *args):
            verdicts[path] = verdicts.get(path, 0) + 1
            return ('SAFE', 'merged') if verdicts[path] == 1 else ('KEEP', 'uncommitted changes')
        with mock.patch.object(machine, 'safe_verdict', side_effect=verdict):
            report, left = self.run_cleanup('--apply')
        self.assertIn('merged', left)
        self.assertIn('kept: uncommitted changes', report)

    def test_a_worktree_outside_orca_with_an_agent_is_kept(self):
        with mock.patch.object(machine, 'agents_in', return_value=[1]):
            self.assertIn('merged', self.run_cleanup('--apply')[1])

    def test_apply_all_also_removes_the_work_of_others_but_never_unpushed_commits(self):
        left = self.run_cleanup('--apply-all')[1]
        self.assertNotIn('stranger', left)
        self.assertIn('unpushed', left)


if __name__ == '__main__':
    unittest.main()
