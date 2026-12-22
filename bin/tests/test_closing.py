"""A finished item's workspace closes, and never with work that exists nowhere else. Uses real git repositories."""
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

from lib import closing, machine, orca, proc

GIT_ENV = {'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com', 'GIT_COMMITTER_NAME': 't',
           'GIT_COMMITTER_EMAIL': 't@example.com', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_COUNT': '1',
           'GIT_CONFIG_KEY_0': 'protocol.file.allow', 'GIT_CONFIG_VALUE_0': 'always'}


def pr(state='MERGED', branch='feature', number=7, head=''):
    return {'state': state, 'headRefName': branch, 'number': number, 'headRefOid': head}


class Finished(unittest.TestCase):
    def verdict(self, prs, phase='SHIP_CHECK', branch='feature', name='cart', side=None):
        return closing.finished({'Item': name, '_phase': {'phase': phase, 'side': side}}, prs, branch)

    def test_open_items_stay(self):
        self.assertEqual(self.verdict([]), (None, None))
        self.assertEqual(self.verdict([pr(), pr('OPEN', 'infra')]), (None, None))
        self.assertEqual(self.verdict([pr('OPEN')], 'DONE')[0], 'wait')
        self.assertEqual(self.verdict([pr(), None], 'DONE')[0], 'wait')

    def test_ended_prs_close_the_workspace_of_their_branch(self):
        own = pr(number=2)
        self.assertEqual(self.verdict([own, pr(branch='infra')]), ('close', own))
        self.assertEqual(self.verdict([pr(branch='infra')])[0], 'wait')

    def test_an_open_question_or_an_abandoned_pr_keeps_the_workspace(self):
        self.assertEqual(self.verdict([pr()], 'BUILDING', side='BLOCKED_OWNER')[0], 'wait')
        self.assertEqual(self.verdict([pr('CLOSED')], 'BUILDING')[0], 'wait')
        self.assertEqual(self.verdict([pr('CLOSED')], 'DONE')[0], 'close')
        self.assertEqual(self.verdict([pr('CLOSED')], 'READY', name='review-7', side='READY')[0], 'close')

    def test_detached_review_checkout_matches_by_number(self):
        found = pr(branch='theirs')
        self.assertEqual(self.verdict([found], branch=None, name='review-7'), ('close', found))
        self.assertEqual(self.verdict([found], branch=None, name='review-8')[0], 'wait')

    def test_done_closes_without_a_pr(self):
        self.assertEqual(self.verdict([], 'DONE'), ('close', None))
        self.assertEqual(self.verdict([pr(branch='renamed')], 'DONE'), ('close', None))


class InUse(unittest.TestCase):
    def setUp(self):
        old = time.time() * 1000 - 3_600_000
        self.session = {'kind': 'chat', 'state': 'done', 'updatedAt': old}
        self.shell = {'handle': 'sh', 'lastOutputAt': old}
        use = lambda module, name, result: self.enterContext(mock.patch.object(module, name, return_value=result))
        self.sessions = use(orca, 'workspace_agents', [self.session])
        self.terminals = use(orca, 'terminals', [self.shell])
        self.outside = use(machine, 'agents_in', [])
        self.idle = use(machine, 'idle_shells', None)

    def test_an_idle_chat_and_quiet_shell_do_not_hold_it(self):
        self.assertIsNone(closing.agent_at_work('/w'))
        self.assertIsNone(closing.command_running('/w'))
        self.outside.assert_called_once_with('/w', outside_orca=True)

    def test_agents_that_hold_it(self):
        for change in ({'state': 'working'}, {'state': 'waiting'}, {'updatedAt': time.time() * 1000}, {'updatedAt': None}):
            with self.subTest(change), mock.patch.dict(self.session, change):
                self.assertIsNotNone(closing.agent_at_work('/w'))
        self.terminals.return_value = [{'agentIdentity': 'claude'}]
        with mock.patch.object(orca, 'terminal_agent_state', return_value=None):
            self.assertIsNotNone(closing.agent_at_work('/w'))
        self.terminals.return_value = []
        self.outside.return_value = [42]
        self.assertIsNotNone(closing.agent_at_work('/w'))

    def test_a_noisy_terminal_holds_it_unless_it_is_at_its_prompt(self):
        self.shell['lastOutputAt'] = time.time() * 1000
        self.assertIsNotNone(closing.command_running('/w'))
        self.idle.return_value = 1
        self.assertIsNone(closing.command_running('/w'))

    def test_one_busy_session_or_terminal_among_quiet_ones_holds_it(self):
        self.sessions.return_value = [self.session, {**self.session, 'state': 'working'}]
        self.assertIsNotNone(closing.agent_at_work('/w'))
        self.sessions.return_value = [self.session, {**self.session, 'updatedAt': time.time() * 1000}]
        self.assertIsNotNone(closing.agent_at_work('/w'))
        self.terminals.return_value = [self.shell, {**self.shell, 'lastOutputAt': time.time() * 1000}]
        self.assertIsNotNone(closing.command_running('/w'))

    def test_an_agent_terminal_is_no_shell_and_holds_only_while_it_works(self):
        self.terminals.return_value = [self.shell, {'agentIdentity': 'claude', 'lastOutputAt': time.time() * 1000}]
        self.assertIsNone(closing.command_running('/w'))
        with mock.patch.object(orca, 'terminal_agent_state', return_value='done'):
            self.assertIsNone(closing.agent_at_work('/w'))

    def test_a_program_in_a_terminal_outside_orca_holds_it(self):
        self.terminals.return_value = []
        self.assertIsNotNone(closing.command_running('/w'))
        self.idle.return_value = 0
        self.assertIsNone(closing.command_running('/w'))


class AgentsIn(unittest.TestCase):
    def test_tells_sessions_of_orca_from_sessions_started_by_hand(self):
        ps = """  1  0 /sbin/launchd
 10  1 /Users/a/Library/Application Support/orca/daemon-host/macos/terminal-host
 11 10 -/bin/zsh
 12 11 claude
 20  1 /Applications/Other.app/Contents/MacOS/term
 21 20 /usr/local/bin/codex
 22 20 node
"""
        run = lambda argv, **_: ps if argv[0] == 'ps' else 'p1\nfcwd\nn/w/app\n'
        with mock.patch.object(proc, 'check', side_effect=run):
            self.assertEqual(machine.agents_in('/w'), [12, 21])
            self.assertEqual(machine.agents_in('/w', outside_orca=True), [21])
            self.assertEqual(machine.agents_in('/other'), [])


class SafeToRemove(unittest.TestCase):
    """origin has main and a submodule. The workspace is a linked worktree on `feature`."""

    def setUp(self):
        self.enterContext(mock.patch.dict(os.environ, GIT_ENV))
        root = os.path.realpath(self.enterContext(tempfile.TemporaryDirectory()))
        self.origin, self.repo, self.path = (f'{root}/{n}' for n in ('origin', 'repo', 'work'))
        library = f'{root}/library'
        for folder in (library, self.origin):
            os.mkdir(folder)
            self.git(folder, 'init', '-q', '-b', 'main')
            self.git(folder, 'commit', '-q', '--allow-empty', '-m', 'start')
        self.git(self.origin, 'submodule', '--quiet', 'add', library, 'lib')
        self.git(self.origin, 'commit', '-q', '-m', 'library')
        self.git(root, 'clone', '-q', self.origin, self.repo)
        self.git(self.repo, 'worktree', 'add', '-q', '-b', 'feature', self.path, 'origin/main')
        self.git(self.path, 'submodule', '--quiet', 'update', '--init')

    def git(self, folder, *args):
        return proc.check(['git', *args], cwd=folder).strip()

    def commit(self, folder=None):
        self.git(folder or self.path, 'commit', '-q', '--allow-empty', '-m', 'work')
        return self.git(folder or self.path, 'rev-parse', 'HEAD')

    def publish(self, ref):
        """The remote gets HEAD as `ref`, as after a push (the command guard refuses a push in tests)."""
        self.git(self.origin, 'fetch', '-q', self.path, f'HEAD:{ref}')

    def verdict(self, *args, **kwargs):
        return machine.safe_verdict(self.path, *args, **kwargs)[0]

    def test_unchanged_checkout_is_safe_and_the_main_checkout_never_is(self):
        self.assertEqual(self.verdict(None), 'SAFE')
        self.assertEqual(machine.safe_verdict(self.repo, None, done=True)[0], 'KEEP')

    def test_changes_and_local_commits_stay(self):
        with open(f'{self.path}/new.txt', 'w') as file:
            file.write('x')
        self.assertEqual(self.verdict(None, done=True), 'KEEP')
        os.remove(f'{self.path}/new.txt')
        self.commit()
        self.assertEqual(self.verdict(None, done=True), 'KEEP')
        self.assertEqual(self.verdict(pr(head=self.git(self.repo, 'rev-parse', 'main'))), 'KEEP')

    def test_pushed_work_needs_an_ended_pr_or_a_done_item(self):
        self.commit()
        self.publish('refs/heads/feature')
        self.git(self.path, 'fetch', '-q')
        self.assertEqual(self.verdict(None), 'KEEP')
        self.assertEqual(self.verdict(pr('OPEN')), 'KEEP')
        self.assertEqual(self.verdict(None, done=True), 'SAFE')
        self.assertEqual(self.verdict(pr('CLOSED', head='0' * 40)), 'SAFE')

    def test_squash_merged_pr_proves_the_work_after_its_branch_is_gone(self):
        reviewed = self.commit()
        head = self.commit()
        self.publish('refs/pull/7/head')
        self.assertEqual(self.verdict(None, done=True), 'KEEP')
        self.assertEqual(self.verdict(pr(head=head)), 'SAFE')
        self.git(self.path, 'checkout', '-q', '--detach', reviewed)  # a review checkout can be behind the PR
        self.assertEqual(self.verdict(pr(head=head)), 'SAFE')
        self.commit()
        self.assertEqual(self.verdict(pr(head=head)), 'KEEP')

    def test_submodule_work_stays(self):
        library = f'{self.path}/lib'
        self.git(library, 'checkout', '-q', '-b', 'local')
        self.commit(library)
        self.git(library, 'checkout', '-q', '--detach', 'origin/main')
        self.assertEqual(self.git(self.path, 'status', '--porcelain'), '')
        self.assertEqual(self.verdict(None), 'KEEP')
        self.git(library, 'branch', '-q', '-D', 'local')
        self.assertEqual(self.verdict(None), 'SAFE')

    def test_hidden_work_stays(self):
        self.git(self.repo, 'config', 'status.showUntrackedFiles', 'no')
        with open(f'{self.path}/new.txt', 'w') as f:
            f.write('x')
        self.assertEqual(self.verdict(None, done=True), 'KEEP')
        os.remove(f'{self.path}/new.txt')
        with open(self.git(self.path, 'rev-parse', '--git-common-dir') + '/info/exclude', 'a') as f:
            f.write('nested\n')
        self.git(self.path, 'worktree', 'add', '-q', '-b', 'inner', f'{self.path}/nested', 'origin/main')
        self.assertEqual(self.verdict(None, done=True), 'KEEP')
        self.git(self.path, 'worktree', 'remove', '--force', '--force', f'{self.path}/nested')
        self.assertEqual(self.verdict(None, done=True), 'SAFE')
        self.git(self.repo, 'worktree', 'lock', self.path)
        self.assertEqual(self.verdict(None, done=True), 'KEEP')

    def test_work_in_a_submodule_with_an_accent_stays(self):
        self.git(self.path, 'submodule', '--quiet', 'add', os.path.dirname(self.origin) + '/library', 'módulo')
        self.git(self.path, 'commit', '-q', '-m', 'module')
        self.publish('refs/heads/feature')
        self.git(self.path, 'fetch', '-q')
        self.assertEqual(self.verdict(None, done=True), 'SAFE')
        self.commit(f'{self.path}/módulo')
        self.git(f'{self.path}/módulo', 'branch', 'local')
        self.git(f'{self.path}/módulo', 'checkout', '-q', '--detach', 'origin/main')
        self.assertEqual(self.verdict(None, done=True), 'KEEP')

    def test_a_missing_folder_never_deletes_an_unpushed_branch(self):
        head = self.commit()
        shutil.rmtree(self.path)
        self.assertEqual(self.verdict(None, done=True), 'SAFE')
        self.git(self.repo, 'worktree', 'prune')
        self.assertFalse(machine.delete_branch('feature', self.repo, pr(head='0' * 40)))
        self.assertIn('feature', self.git(self.repo, 'branch', '--contains', head))
        self.assertTrue(machine.delete_branch('feature', self.repo, pr(head=head)))
        self.assertEqual(self.git(self.repo, 'branch', '--list', 'feature'), '')


if __name__ == '__main__':
    unittest.main()
