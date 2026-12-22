"""Exercise the actual duties with isolated boards and fake external tools."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from lib import autopilot as auto, closing, config, gh, machine, orca, proc, projects, shipping, usage
from tests.test_shipping import HEAD, facts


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
        self.use(gh, 'pr_state', {'state': 'MERGED', 'headRefName': 'feature', 'number': 42})
        self.servers = self.use(machine, 'listening_servers', [])
        self.stacks = self.use(machine, 'docker_stacks', [])
        self.safe = self.use(machine, 'safe_verdict', ('SAFE', 'merged'))
        self.at_work = self.use(closing, 'agent_at_work')
        self.command = self.use(closing, 'command_running')
        self.stop = self.use(auto, 'stop_servers', [])
        self.down = self.use(machine, 'compose_down')
        self.rm = self.use(orca, 'worktree_rm')
        self.branch = self.use(machine, 'delete_branch', True)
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
        for action in (self.stop, self.down, self.rm, self.branch):
            action.assert_not_called()
        self.assertFalse(self.state.done)

    def test_keep_blocks_every_cleanup_action_even_on_repeat(self):
        self.repos()
        p = self.project()
        self.stacks.return_value = [dict(name='review1', compose=True, folder=str(self.home / 'work/REVIEWS'))]
        self.safe.return_value = ('KEEP', 'uncommitted changes')
        for _ in range(2):
            auto.close_finished(self.tick)
        self.assert_kept()
        self.safe.return_value = ('SAFE', 'merged')
        self.at_work.return_value = 'an agent works'
        auto.close_finished(self.tick)
        self.assert_kept()
        self.at_work.return_value = None
        self.safe.side_effect = [('SAFE', 'merged'), ('KEEP', 'changed')]
        auto.close_finished(self.tick)
        self.assert_kept()
        self.assertIn('READY', Path(p.path('board.md')).read_text())

    def test_running_command_keeps_the_workspace(self):
        self.repos('shop')
        self.command.return_value = 'a command may still run'
        auto.close_finished(self.tick)
        self.rm.assert_not_called()
        self.command.return_value = None
        auto.close_finished(self.tick)
        self.rm.assert_called_once()

    def test_done_item_without_a_pr_closes_unless_an_open_item_shares_the_workspace(self):
        shop, other = self.repos('shop', 'other')
        item, path = shop.board.items[0], shop.board.items[0]['_path']
        item.update(PR='', _phase={'phase': 'BUILDING'})
        other.board.items[0].update(PR='', _path=path)
        auto.close_finished(self.tick)
        item['_phase'] = {'phase': 'DONE'}
        auto.close_finished(self.tick)
        self.rm.assert_not_called()
        other.board.items[0]['_phase'] = {'phase': 'DONE'}
        auto.close_finished(self.tick)
        self.rm.assert_called_once_with(path)
        self.assertEqual([item['_path'], other.board.items[0]['_path']], [None, None])
        self.assertTrue(self.safe.call_args.args[3])

    def events(self, project):
        file = Path(project.path('events.jsonl'))
        return file.read_text() if file.exists() else ''

    def test_a_normal_item_keeps_its_phase_plans_and_screenshots(self):
        project, = self.repos('shop')
        guide = Path(project.path('plans/review-42.md'))
        guide.parent.mkdir()
        guide.write_text('plan')
        auto.close_finished(self.tick)
        self.rm.assert_called_once()
        self.assertTrue(guide.exists())
        self.assertNotIn('DONE', Path(project.path('board.md')).read_text())

    def test_work_that_appears_while_docker_stops_is_kept(self):
        project, = self.repos('shop')
        self.stacks.return_value = [dict(name='db', compose=True, folder=project.board.items[0]['_path'])]
        self.down.side_effect = lambda *_, **__: setattr(self.safe, 'return_value', ('KEEP', 'uncommitted changes'))
        auto.close_finished(self.tick)
        self.down.assert_called_once()
        self.rm.assert_not_called()
        self.assertIn('db down', self.events(project))

    def test_servers_stop_once_for_a_command_that_stays(self):
        project, = self.repos('shop')
        self.servers.return_value = [{'pid': 5, 'ports': ['1'], 'cwd': project.board.items[0]['_path']}]
        self.stop.return_value = ['pid 5 stopped']
        self.command.return_value = closing.COMMAND
        for _ in range(3):
            auto.close_finished(self.tick)
        self.stop.assert_called_once()
        self.assertIn('pid 5 stopped', self.events(project))

    def test_a_failed_removal_or_machine_read_is_told_and_changes_nothing(self):
        project, = self.repos('shop')
        self.stacks.side_effect = proc.CommandFailed('docker')
        auto.close_finished(self.tick)
        self.assert_kept()
        self.stacks.side_effect = None
        self.rm.side_effect = orca.OrcaError('exit 1')
        auto.close_finished(self.tick)
        auto.close_finished(self.tick)
        self.assertEqual(len(self.tick.tells), 1)
        self.assertIn('could not remove', self.events(project))
        self.branch.assert_not_called()

    def test_a_kept_branch_is_named_and_a_detached_checkout_has_none(self):
        project, = self.repos('shop')
        self.branch.return_value = False
        auto.close_finished(self.tick)
        self.assertIn('branch feature kept', self.events(project))
        self.branch.reset_mock()
        self.snap.branch.return_value = None
        project.board.items[0].update(_path='/work/again', _phase={'phase': 'DONE'})
        auto.close_finished(self.tick)
        self.branch.assert_not_called()

    def test_a_review_ends_although_its_row_changed_or_its_workspace_is_gone(self):
        self.repos()
        project = self.project()
        board = Path(project.path('board.md'))
        row = board.read_text()
        self.rm.side_effect = lambda _: board.write_text(row.replace('slot 1', 'slot 2'))
        auto.close_finished(self.tick)
        self.assertIn('DONE', board.read_text())
        self.assertIn('slot 2', board.read_text())
        board.write_text(row)
        project.board.items[0]['_path'] = None
        auto.close_finished(self.tick)
        self.assertIn('DONE', board.read_text())

    def test_a_dry_run_says_what_it_would_do_and_tells_nobody(self):
        self.repos()
        project = self.project()
        self.stacks.return_value = [dict(name='db', compose=True, folder=project.board.items[0]['_path'])]
        self.tick.apply = False
        auto.close_finished(self.tick)
        for part in ('PR #42 merged', 'down -v', 'delete plans/review-42.md'):
            self.assertIn(part, self.tick.lines[-1])
        self.safe.return_value = ('KEEP', 'uncommitted changes')
        auto.close_finished(self.tick)
        self.assertEqual(self.tick.tells, [])
        self.assert_kept()

    def test_dispatcher_hears_once_why_finished_work_stays(self):
        self.repos('shop')
        self.safe.return_value = ('KEEP', 'uncommitted changes')
        for _ in range(2):
            auto.close_finished(self.tick)
        self.assertEqual(len(self.tick.tells), 1)
        self.assertIn('uncommitted changes', self.tick.tells[0])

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
        auto.close_finished(self.tick)
        self.down.assert_called_once_with('review3', volumes=True)
        self.rm.assert_called_once_with(str(self.home / 'work/REVIEWS'))
        self.branch.assert_called_once_with('feature', '/repo', gh.pr_state.return_value)
        self.assertTrue(sibling.exists())
        self.assertFalse(guide.exists() or shots.exists())
        self.assertIn('DONE', Path(p.path('board.md')).read_text())

    def test_orca_failure_leaves_later_items_runnable(self):
        self.repos('one', 'two')
        self.at_work.side_effect = [orca.OrcaError('unreadable'), None, None, None]
        auto.close_finished(self.tick)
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
        self.use(gh, 'merge_method')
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

    def test_dispatcher_hears_once_that_a_pinned_step_must_run_again(self):
        project, = self.repos('shop')
        self.use(gh, 'pr_state', {'state': 'OPEN', 'number': 42})
        held = dict(action=None, facts=facts(), label='ok', label_blockers=[], queue_blockers=[])
        status = self.use(shipping, 'ship_status', {**held, 'pins': ['AUDIT must run on opus']})
        auto.label_and_queue(self.tick)
        auto.label_and_queue(self.tick)
        self.assertEqual(len(self.tick.tells), 1)
        self.assertIn('AUDIT must run on opus', self.tick.tells[0])
        status.return_value = {**held, 'pins': []}
        auto.label_and_queue(self.tick)
        status.return_value = {**held, 'pins': ['AUDIT must run on opus']}
        auto.label_and_queue(self.tick)
        self.assertEqual(len(self.tick.tells), 2)

    def test_without_a_merge_queue_the_merge_names_its_method(self):
        self.repos('one')
        gh.pr_state.return_value = {'state': 'OPEN'}
        self.use(shipping, 'ship_status', dict(action='merge', facts=facts(), label='ok'))
        self.use(gh, 'merge_method', '--squash')
        auto.label_and_queue(self.tick)
        self.assertEqual(self.run.call_args.args[0][-1], '--squash')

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
    def test_worktree_removal_never_forces_a_working_session(self):
        with mock.patch.object(orca, 'workspace_agents', return_value=[{'state': 'working'}]), \
             mock.patch.object(orca, 'call') as call, self.assertRaises(orca.OrcaError):
            orca.worktree_rm('/work/example')
        call.assert_not_called()
