"""An open item keeps its latest agent. Only a newer kept agent, or the end of the workspace, closes one."""
import unittest
from unittest import mock

from lib import autopilot, orca, workspaces

PATH = '/work/shop'


def worker(name, release='retained', status='completed', owner='owned', run='run', path=PATH):
    return workspaces.worker_record({
        'dispatchId': name, 'dispatchStatus': status, 'agentTerminalHandle': f'structworker_{name}',
        'resource': {'worktreeId': f'repo::{path}', 'ownershipState': owner, 'releaseState': release,
                     'endpointIncarnation': f'structured:{name.split("-")[0]}'},
        'projection': {'liveness': {'verdict': 'exited'}}}, {}, run)


def chat(name, state='done'):
    return {'kind': 'chat', 'orcaSessionId': name, 'state': state, 'updatedAt': 1, 'paneKey': f'structured-{name}'}


class ItemAgent(unittest.TestCase):
    def setUp(self):
        project = mock.Mock(id='shop')
        self.items = project.board.items = [{'Item': 'cart', '_path': PATH, '_phase': {'phase': 'BUILDING'}}]
        self.snap = mock.Mock(projects=[project], workers={})
        self.snap.failed.return_value = False
        self.tick = autopilot.Tick(True, mock.Mock(done={}, skips={}), self.snap)
        self.tick.apply = True
        self.tick.event = mock.Mock()
        self.sessions = self.use('workspace_agents', [chat('new'), chat('old')])
        self.tabs = self.use('terminals', [])
        self.keep, self.release = self.use('worker_keep_open'), self.use('worker_release')

    def use(self, name, result=None):
        return self.enterContext(mock.patch.object(orca, name, return_value=result))

    def run_duty(self, *workers):
        self.tick.state.done.clear()
        self.keep.reset_mock()
        self.release.reset_mock()
        self.snap.workers = {'other project': list(workers)}
        autopilot.item_agent(self.tick)
        return [c.args[0] for c in self.keep.call_args_list], [c.args[0] for c in self.release.call_args_list]

    def test_keeps_the_newest_agent_even_while_it_works(self):
        for status in ('dispatched', 'completed'):
            self.assertEqual(self.run_duty(worker('new', 'not_requested', status), worker('old', 'not_requested')),
                             (['new'], []))
        autopilot.item_agent(self.tick)
        self.keep.assert_called_once()

    def test_newer_kept_agent_closes_the_finished_one(self):
        self.assertEqual(self.run_duty(worker('new', status='dispatched'), worker('old')), ([], ['old']))

    def test_helper_beside_the_item_agent_changes_nothing(self):
        self.assertEqual(self.run_duty(worker('new', 'not_requested'), worker('old')), ([], []))

    def test_never_closes_a_working_reused_taken_over_or_unordered_agent(self):
        new = worker('new')
        self.assertEqual(self.run_duty(new, worker('old', status='dispatched')), ([], []))
        self.assertEqual(self.run_duty(new, worker('old', owner='user_owned')), ([], []))
        self.assertEqual(self.run_duty(new, worker('old', run='another')), ([], []))
        self.assertEqual(self.run_duty(worker('old-2'), new, worker('old-1')), ([], ['new']))
        self.sessions.return_value = [chat('new'), chat('old', 'working')]
        self.assertEqual(self.run_duty(new, worker('old')), ([], []))

    def test_a_closed_newer_agent_does_not_replace_the_open_one(self):
        self.sessions.return_value = [chat('old')]
        self.assertEqual(self.run_duty(worker('new'), worker('old')), ([], []))
        self.assertEqual(self.run_duty(worker('new', 'released'), worker('old', 'not_requested')), (['old'], []))

    def test_matches_a_terminal_agent_by_its_pane(self):
        self.sessions.return_value = [{'kind': 'terminal', 'paneKey': 'tab:leaf', 'state': 'done'}]
        self.tabs.return_value = [{'handle': 'structworker_new', 'tabId': 'tab', 'leafId': 'leaf'}]
        self.assertEqual(self.run_duty(worker('new', 'not_requested')), (['new'], []))

    def test_leaves_done_shared_and_unreadable_items_and_dry_runs(self):
        pair = worker('new'), worker('old')
        self.items[0]['_phase'] = {'phase': 'DONE'}
        self.assertEqual(self.run_duty(*pair), ([], []))
        self.items[0]['_phase'] = {'phase': 'BUILDING'}
        self.snap.failed.return_value = True
        self.assertEqual(self.run_duty(*pair), ([], []))
        self.snap.failed.return_value = False
        self.tick.apply = False
        self.assertEqual(self.run_duty(*pair), ([], []))
        self.assertIn('WOULD close the replaced agent (old)', self.tick.lines[-1])
        self.tick.apply = True
        self.items.append(dict(self.items[0], Item='checkout'))
        self.assertEqual(self.run_duty(*pair), ([], []))


class FinishedChats(unittest.TestCase):
    def test_only_our_settled_quiet_chats_close_with_the_workspace(self):
        tick = mock.Mock()
        tick.snap.workers = {'shop': [worker('a'), worker('b', status='dispatched'), worker('c', owner='user_owned')]}
        close = lambda *sessions: autopilot.finished_chats(tick, PATH, sessions)
        self.assertEqual(close(chat('a')), ['a'])
        self.assertEqual(close({'kind': 'terminal'}), [])
        for other in ('b', 'c', 'owner'):
            self.assertIsNone(close(chat('a'), chat(other)))
        self.assertIsNone(close(dict(chat('a'), updatedAt=autopilot.time.time() * 1000)))


if __name__ == '__main__':
    unittest.main()
