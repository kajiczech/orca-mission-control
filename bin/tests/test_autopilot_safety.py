"""Exercise the actual duties with isolated boards and fake external tools."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from lib import autopilot as auto, config, gh, machine, orca, proc, projects, shipping, usage
from tests.test_decisions import facts, HEAD


class Duties(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, MC_DRY='0'))
        self.enterContext(mock.patch.object(config, 'PROJECTS', str(self.home)))
        self.state = auto.State(self.home / 'state.json')
        self.state.new = False
        self.snap = mock.Mock(projects=[], workers={}, errors={})
        self.snap.branch.return_value = 'feature'
        self.snap.failed.return_value = False
        self.tick = auto.Tick(True, self.state, self.snap)
        self.use(gh, 'pr_state', {'state': 'MERGED', 'headRefName': 'feature'})
        self.servers = self.use(machine, 'listening_servers', [])
        self.stacks = self.use(machine, 'docker_stacks', [])
        self.safe = self.use(machine, 'safe_verdict', ('SAFE', 'merged'))
        self.agents = self.use(machine, 'agents_in', [])
        self.sessions = self.use(orca, 'workspace_agents', [])
        self.stop = self.use(auto, 'stop_servers', [])
        self.down = self.use(machine, 'compose_down')
        self.close = self.use(orca, 'terminals_close')
        self.rm = self.use(orca, 'worktree_rm')
        self.branch = self.use(machine, 'delete_branch', SimpleNamespace(returncode=0))
        self.run = self.use(proc, 'check', '')

    def use(self, module, name, result=None):
        return self.enterContext(mock.patch.object(module, name, return_value=result))

    def project(self, name='REVIEWS', repo='shop'):
        folder = self.home / name
        folder.mkdir()
        (folder / 'WORKFLOW.md').write_text(f'---\nrepo: {repo}\nstatus: ACTIVE\n---\n')
        (folder / 'board.md').write_text('| Item | PR | Phase | Ports |\n|---|---|---|---|\n'
                                        '| review-42 | #42 | READY | slot 1 |\n')
        p = projects.Project(str(folder))
        workspace = self.home / 'work' / name
        workspace.mkdir(parents=True)
        p.board.items[0].update(_path=str(workspace), _phase={'phase': 'READY', 'side': None, 'unknown': None})
        self.snap.projects.append(p)
        return p

    def repos(self, *names):
        cfg = self.use(config, 'load', mock.Mock()).return_value
        cfg.repos = [SimpleNamespace(github='org/' + name) for name in names]
        cfg.repo.side_effect = lambda name: SimpleNamespace(github='org/' + name, base='main', checkout='/repo')
        cfg.area.return_value = None
        return [self.project(n, n) for n in names]

    def assert_kept(self):
        for action in (self.stop, self.down, self.close, self.rm, self.branch):
            action.assert_not_called()
        self.assertFalse(self.state.done)

    def test_keep_blocks_every_cleanup_action_even_on_repeat(self):
        self.repos()
        p = self.project()
        self.stacks.return_value = [dict(name='review1', compose=True, folder=str(self.home / 'work/REVIEWS'))]
        self.safe.return_value = ('KEEP', 'uncommitted changes')
        for _ in range(2):
            auto.pr_closed(self.tick)
        self.assert_kept()
        self.safe.return_value = ('SAFE', 'merged')
        for session in [dict(kind='chat', state='done'), dict(kind='terminal', state='working')]:
            self.sessions.return_value = [session]
            auto.pr_closed(self.tick)
            self.assert_kept()
        self.sessions.return_value = []
        self.agents.return_value = [71]
        with mock.patch.object(auto, 'agents_idle', return_value=False):
            auto.pr_closed(self.tick)
        self.assert_kept()
        self.agents.return_value = []
        self.safe.side_effect = [('SAFE', 'merged'), ('KEEP', 'changed')]
        auto.pr_closed(self.tick)
        self.assert_kept()
        self.assertIn('READY', Path(p.path('board.md')).read_text())

    def test_cleanup_rechecks_sessions_and_stops_after_surviving_agent(self):
        self.repos('shop')
        self.agents.return_value = [71]
        with mock.patch.object(auto, 'agents_idle', return_value=True), mock.patch.object(auto.time, 'sleep'):
            auto.pr_closed(self.tick)
        self.close.assert_called_once()
        self.stop.assert_not_called()
        self.down.assert_not_called()
        self.rm.assert_not_called()

    def test_merged_item_closes_its_own_finished_chat_and_frees_the_workspace(self):
        self.repos('shop')
        path = str(self.home / 'work/shop')
        self.snap.workers = {'shop': [dict(id='ctx', run='run', owned=True, session='s', tab='x', path=path, live='exited',
                                           status='completed', release='retained', retained=True)]}
        session = dict(kind='chat', state='done', orcaSessionId='s', updatedAt=1)
        self.use(orca, 'terminals', [])
        release = self.use(orca, 'worker_release')
        self.sessions.side_effect = [[session], []]
        with mock.patch.object(auto.time, 'sleep'):
            auto.pr_closed(self.tick)
        release.assert_called_once_with('ctx')
        self.rm.assert_called_once_with(path)

    def test_closed_review_removes_only_its_own_files_and_marks_immediately(self):
        self.repos()
        p = self.project()
        shots = Path(p.path('screenshots/review-42'))
        shots.mkdir(parents=True)
        guide = Path(p.path('plans/review-42.md'))
        guide.parent.mkdir()
        guide.write_text('review')
        sibling = guide.with_name('review-43.md')
        sibling.write_text('other')
        self.stacks.return_value = [
            dict(name='review3', compose=True, folder=str(self.home / 'work/REVIEWS')),
            dict(name='review1', compose=True, folder='/another/workspace'),
        ]
        auto.pr_closed(self.tick)
        self.down.assert_called_once_with('review3', volumes=True)
        self.rm.assert_called_once_with(str(self.home / 'work/REVIEWS'))
        self.branch.assert_called_once_with('feature', '/repo')
        self.assertTrue(sibling.exists())
        self.assertFalse(guide.exists() or shots.exists())
        self.assertIn('DONE', Path(p.path('board.md')).read_text())
        self.assertEqual(json.loads(self.state.path.read_text())['done'], self.state.done)
        self.assertTrue(self.state.done)

    def test_orca_failure_leaves_later_items_runnable(self):
        self.repos('one', 'two')
        self.sessions.side_effect = [orca.OrcaError('unreadable'), [], []]
        auto.pr_closed(self.tick)
        self.rm.assert_called_once_with(str(self.home / 'work/two'))
        self.assertIn('unreadable', self.tick.lines[0])

    def test_approval_stops_once_only_after_latest_decision(self):
        self.repos()
        self.project()
        review = self.use(gh, 'latest_owner_review', {'state': 'CHANGES_REQUESTED'})
        self.stacks.return_value = [dict(name='review1', compose=True, folder=str(self.home / 'work/REVIEWS'))]
        auto.review_approved(self.tick)
        self.down.assert_not_called()
        review.return_value = {'state': 'APPROVED', 'id': 12}
        auto.review_approved(self.tick)
        auto.review_approved(self.tick)
        self.down.assert_called_once_with('review1')
        self.rm.assert_not_called()

    def test_same_pr_and_head_in_two_repos_ship_independently(self):
        self.repos('one', 'two')
        gh.pr_state.return_value = {'state': 'OPEN'}
        status = self.use(shipping, 'ship_status', dict(action='merge', facts=facts(), label='ok'))
        auto.label_and_queue(self.tick)
        auto.label_and_queue(self.tick)
        self.assertTrue(status.call_args.kwargs['fresh'])
        for name in ('one', 'two'):
            self.run.assert_any_call(['gh', 'pr', 'merge', '42', '--repo', 'org/' + name,
                                      '--match-head-commit', HEAD], timeout=120)
        self.assertEqual(self.run.call_count, 2)
        status.return_value['action'] = 'label'
        self.run.side_effect = proc.CommandFailed('rejected')
        auto.label_and_queue(self.tick)
        self.assertEqual(len(self.state.done), 2)
        self.run.side_effect = None
        auto.label_and_queue(self.tick)
        self.assertEqual(len(self.state.done), 4)
        self.assertIn('--add-label', self.run.call_args.args[0])

    def test_existing_marks_migrate_only_when_unambiguous(self):
        self.state.done = {'released:42': 'then', 'label:42:hash': 'today', 'budget:x': 'now'}
        repo = SimpleNamespace(github='org/shop')
        self.state.scope_marks([repo, SimpleNamespace(github='org/other')])
        self.assertIn('released:42', self.state.done)
        self.state.scope_marks([repo])
        self.state.scope_marks([repo])
        self.assertEqual(self.state.done, {'released:org/shop:42': 'then', 'label:org/shop:42:hash': 'today',
                                           'budget:x': 'now'})

    def test_releases_are_scoped_by_repo(self):
        self.repos('one', 'two')
        release = self.use(gh, 'release_state', {'state': 'released', 'url': 'https://example.org'})
        auto.release(self.tick)
        auto.release(self.tick)
        self.assertEqual(release.call_count, 2)
        self.assertEqual(set(self.state.done), {'released:org/one:42', 'released:org/two:42'})

    def test_cap_transitions_only_once(self):
        read = self.use(usage, 'read', {'five_hour': 99})
        auto.usage_cap(self.tick)
        auto.usage_cap(self.tick)
        self.assertTrue(self.state.cap_on)
        read.return_value = {'five_hour': 40}
        auto.usage_cap(self.tick)
        self.assertFalse(self.state.cap_on)
        self.assertEqual(len(self.tick.tells), 2)

    def test_dry_overrides_apply_before_build_and_all_duties(self):
        self.repos('shop')
        self.use(usage, 'read', {'five_hour': 99})
        self.use(auto.snapshot, 'Snapshot', self.snap)
        self.use(auto, 'State', self.state)
        self.use(auto.build, 'ensure')
        self.use(auto, 'send_tells')
        self.use(auto.cost, 'item', {'over': 'budget'})
        before = {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        with mock.patch.dict(os.environ, MC_DRY='1'):
            lines = auto.tick(apply=True)
        self.assertTrue(any('WOULD' in line for line in lines))
        self.assertEqual(before, {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()})
        auto.build.ensure.assert_not_called()
        auto.send_tells.assert_not_called()
        self.assert_kept()


class CleanupGuards(unittest.TestCase):
    def test_worktree_removal_never_forces_a_live_session(self):
        with mock.patch.object(orca, 'workspace_agents', return_value=[{'state': 'done'}]), \
             mock.patch.object(orca, 'call') as call, self.assertRaises(orca.OrcaError):
            orca.worktree_rm('/work/example')
        call.assert_not_called()

    def test_git_guards(self):
        ok = SimpleNamespace(returncode=0, stdout='')
        bad = SimpleNamespace(returncode=1, stdout='')
        failed = SimpleNamespace(returncode=128, stdout='')
        local = SimpleNamespace(returncode=0, stdout='local')
        tip = SimpleNamespace(returncode=0, stdout='tip')
        merged = dict(number=4, state='MERGED', headRefOid='tip')
        closed = dict(merged, state='CLOSED')
        for results, branch, pr, expected in [
            ([bad], 'feature', merged, 'KEEP'), ([local], 'feature', merged, 'KEEP'),
            ([ok], None, merged, 'KEEP'), ([ok], '', merged, 'KEEP'),
            ([ok, failed], 'feature', merged, 'KEEP'), ([ok, ok], 'feature', merged, 'KEEP'),
            ([ok, tip], 'feature', merged, 'SAFE'), ([ok, local, ok], 'feature', None, 'SAFE'),
            ([ok, local, failed], 'feature', closed, 'KEEP'),
            ([ok, local, bad, local], 'feature', closed, 'KEEP'),
            ([ok, local, bad, failed], 'feature', merged, 'KEEP'),
            ([ok, local, bad, ok], 'feature', closed, 'SAFE'),
            ([ok, local, bad, ok], 'feature', None, 'KEEP'),
            ([ok, local, bad, ok], 'feature', dict(merged, state='OPEN'), 'KEEP'),
        ]:
            with self.subTest(expected=expected, pr=pr), mock.patch.object(machine, 'git', side_effect=results):
                self.assertEqual(machine.safe_verdict('.', branch, pr)[0], expected)
